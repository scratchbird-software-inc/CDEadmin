##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Provider-neutral Object Explorer hierarchy presentation.

Provider resource identities and authority paths remain opaque.  The
navigator uses only the provider-owned display path and resource kind to
construct visual folders and parent/child relationships.
"""

from __future__ import annotations

import base64
import ipaddress
import json
from collections.abc import Mapping
from pathlib import PurePath


class ProviderNavigatorError(ValueError):
    """A navigator token or provider presentation is invalid."""


_KIND_LABELS = {
    'character-set': 'Character sets',
    # Irregular plurals the generic rule gets wrong (seen on the PostgreSQL
    # system branch, 2026-11-11).
    'operator-class': 'Operator classes',
    'operator-family': 'Operator families',
    'text-search-dictionary': 'Text search dictionaries',
    'constraint': 'Constraints',
    'database': 'Databases',
    'domain': 'Domains',
    'event': 'Jobs and events',
    'exception': 'Exceptions',
    'extension': 'Extensions',
    'external-function': 'External functions',
    'blob-filter': 'BLOB filters',
    'function': 'Functions',
    'native-function': 'Native callable functions',
    'compile-option': 'Runtime compile options',
    'index': 'Indexes',
    'package': 'Packages',
    'partition': 'Partitions',
    'plugin': 'Extensions and plugins',
    'component': 'Server components',
    'library': 'Stored libraries',
    'loadable-function': 'Server loadable functions',
    'group-replication': 'Group Replication',
    'group-replication-member': 'Group members',
    'privilege': 'Roles and grants',
    'procedure': 'Procedures',
    'publication': 'Replication objects',
    'replication-channel': 'Replication objects',
    'replica-node': 'Replica Nodes',
    'pgagent-job': 'pgAgent Jobs',
    'resource-group': 'Resource groups',
    'role': 'Roles',
    'authentication-mapping': 'Local authentication mappings',
    'global-authentication-mapping': 'Global authentication mappings',
    'schema': 'Schemas',
    'sequence': 'Sequences',
    'server-link': 'Server links',
    'service-operation': 'Service operations',
    'table': 'Tables',
    'tablespace': 'Tablespaces and filespaces',
    'trigger': 'Triggers',
    'type': 'Types',
    'user': 'Users',
    'view': 'Views',
}


def kind_label(kind):
    """Return a readable plural label without imposing an object model."""
    value = str(kind or '').strip()
    if not value:
        raise ProviderNavigatorError('resource kind is required')
    if value in _KIND_LABELS:
        return _KIND_LABELS[value]
    words = value.replace('_', ' ').replace('-', ' ').strip()
    label = words[:1].upper() + words[1:]
    if len(label) > 1 and label.endswith('y') and label[-2].lower() not in 'aeiou':
        return label[:-1] + 'ies'  # policy -> policies
    return label + ('' if label.endswith('s') else 's')


def server_display_name(host, fallback):
    """Return the physical server label used by the Object Explorer.

    Connection-profile names remain metadata.  The tree itself represents
    ownership, so a loopback endpoint is the ``localhost`` server and its
    databases appear below that server.
    """
    value = str(host or '').strip()
    fallback_value = str(fallback or '').strip()
    if not value:
        return fallback_value
    unbracketed = value[1:-1] if (
        value.startswith('[') and value.endswith(']')
    ) else value
    if unbracketed.casefold() in {'localhost', 'localhost.localdomain'}:
        return 'localhost'
    try:
        if ipaddress.ip_address(unbracketed).is_loopback:
            return 'localhost'
    except ValueError:
        pass
    return value


def is_loopback_server(host):
    """Return whether a configured server identifies the local machine."""
    return server_display_name(host, '') == 'localhost'


def encode_navigator_state(state):
    """Encode non-secret presentation state for a child URL."""
    if not isinstance(state, dict):
        raise ProviderNavigatorError('navigator state must be an object')
    raw = json.dumps(
        state, sort_keys=True, separators=(',', ':'), ensure_ascii=False,
    ).encode('utf-8')
    return base64.urlsafe_b64encode(raw).decode('ascii').rstrip('=')


def decode_navigator_state(token):
    """Decode and strictly validate a navigator child token."""
    if not isinstance(token, str) or not token or len(token) > 16384:
        raise ProviderNavigatorError('navigator token is invalid')
    try:
        padding = '=' * (-len(token) % 4)
        state = json.loads(base64.urlsafe_b64decode(
            token + padding
        ).decode('utf-8'))
    except Exception as exc:
        raise ProviderNavigatorError('navigator token is invalid') from exc
    if not isinstance(state, dict) or set(state).difference({
        'scope', 'target_id', 'database', 'display_name', 'parent_path',
        'resource_kind', 'resource_id', 'object_scope', 'virtual_branch',
    }):
        raise ProviderNavigatorError('navigator state is invalid')
    if state.get('scope') not in {'database', 'server', 'kind', 'resource'}:
        raise ProviderNavigatorError('navigator scope is invalid')
    if state.get('object_scope') not in {None, 'user', 'system'}:
        raise ProviderNavigatorError('navigator object scope is invalid')
    path = state.get('parent_path', [])
    if not isinstance(path, list) or not all(
        isinstance(item, str) and item for item in path
    ):
        raise ProviderNavigatorError('navigator display path is invalid')
    for name in ('target_id', 'database', 'display_name', 'resource_kind',
                 'resource_id', 'virtual_branch'):
        value = state.get(name)
        if value is not None and not isinstance(value, str):
            raise ProviderNavigatorError(
                f'navigator {name.replace("_", " ")} is invalid'
            )
    return state


def database_entries(catalog):
    """Present retained and legacy route databases as server children."""
    if not isinstance(catalog, dict):
        raise ProviderNavigatorError('database catalog is invalid')
    entries = []
    for target in catalog.get('targets', []):
        if not isinstance(target, dict):
            raise ProviderNavigatorError('database target is invalid')
        target_id = target.get('target_id')
        database = target.get('database')
        display_name = target.get('display_name')
        if not all(
            isinstance(item, str) and item.strip()
            for item in (target_id, database, display_name)
        ):
            raise ProviderNavigatorError('database target is incomplete')
        entries.append({
            'target_id': target_id,
            'database': database,
            'display_name': display_name,
            'active': target.get('active') is True,
            'legacy': False,
        })
    legacy = catalog.get('legacy_route_database')
    if (
        not entries and
        isinstance(legacy, (str, int)) and
        not isinstance(legacy, bool) and
        str(legacy).strip()
    ):
        legacy_value = str(legacy)
        name = PurePath(legacy_value).name or legacy_value
        entries.append({
            'target_id': 'legacy-route-database',
            'database': legacy_value,
            'display_name': name,
            'active': True,
            'legacy': True,
        })
    return entries


_SERVER_SCOPED_SECURITY_KINDS = {
    'mysql': frozenset({'user', 'role'}),
    'mariadb': frozenset({'user', 'role'}),
    'tidb': frozenset({'user', 'role'}),
    'dolt': frozenset({'user', 'role'}),
    'cockroachdb': frozenset({'role'}),
    'yugabytedb': frozenset({'role'}),
    'postgresql': frozenset({'role'}),
}


def _is_server_navigator_state(state):
    return (
        state.get('scope') == 'server'
        or state.get('target_id') == 'cdeadmin-server-scope'
    )


def resource_children(resources, state, visual_catalog=None):
    """Return immediate group or resource presentations for one tree node."""
    if not isinstance(resources, (list, tuple)):
        raise ProviderNavigatorError('provider resources must be an array')
    state = dict(state)
    prepared = _prepared_resources(resources, state)
    engine_id = (visual_catalog or {}).get('engine_id')
    if not _is_server_navigator_state(state):
        omitted_server_kinds = _SERVER_SCOPED_SECURITY_KINDS.get(
            engine_id, frozenset()
        )
        prepared = [
            item for item in prepared
            if not (
                (item['resource_kind'] in omitted_server_kinds)
                or (
                    item['resource_kind'] in {'user', 'role'}
                    and (
                        resource_native(item['_source']).get('navigator_scope') == 'server'
                        or ((item['_source'].get('extensions') or {}).get('cdeadmin') or {}).get('navigator_scope') == 'server'
                    )
                )
                or (
                    item['resource_kind'] == 'privilege'
                    and (
                        resource_native(item['_source']).get('scope') == 'global'
                        or resource_native(item['_source']).get('level') == 'global'
                        or ((item['_source'].get('extensions') or {}).get('cdeadmin') or {}).get('navigator_scope') == 'server'
                    )
                )
            )
        ]
    if engine_id == 'firebird':
        from .providers.firebird.navigation import children
        result = children(resources, prepared, state, visual_catalog=visual_catalog)
        if result is not None:
            return result
    scope = state['scope']
    parent_path = tuple(state.get('parent_path') or ())
    collapsed_database_owners = (
        _collapsed_database_owner_ids(resources, state)
        if scope in {'database', 'kind'} and not parent_path else set()
    )

    def belongs_to_parent(item):
        owner = resource_native(item['_source']).get(
            'navigator_parent_resource_id')
        return (not owner or owner == state.get('resource_id') or
                owner in collapsed_database_owners)

    paths = {tuple(item['_navigator_path']) for item in prepared}
    system_paths = [
        tuple(item['_navigator_path']) for item in prepared
        if resource_native(item['_source']).get('system_object') is True
        and not any(tuple(item['_navigator_path'][:size]) in paths
                    for size in range(1, len(item['_navigator_path'])))
    ]

    # An object is a system object when its path starts with a system path. Looking each prefix of its path up in a
    # set gives that answer without comparing it with every system path (thousands of objects against hundreds of
    # system paths made every tree expansion quadratic).
    system_path_set = set(system_paths)

    def is_system(item):
        path = tuple(item['_navigator_path'])
        return any(path[:size] in system_path_set for size in range(len(path) + 1))

    system_folder = []
    if scope == 'database' and not state.get('object_scope') and system_paths:
        system_folder = [{
            'node_type': 'group', 'label': 'sys',
            'resource_kind': 'system-objects', 'parent_path': [],
            'has_children': True, 'object_scope': 'system',
            'scope': 'database',
        }]
    if system_paths:
        prepared = [item for item in prepared if is_system(item) == (
            state.get('object_scope') == 'system')]

    if scope in {'database', 'server', 'resource'}:
        if scope == 'resource' and not _resource_exists(
            prepared, state.get('resource_id'), parent_path
        ):
            raise ProviderNavigatorError(
                'navigator resource is unavailable'
            )
        present_kinds = {
            item['resource_kind'] for item in prepared
            if len(item['_navigator_path']) == len(parent_path) + 1 and
            tuple(item['_navigator_path'][:len(parent_path)]) == parent_path
            and belongs_to_parent(item)
        }
        kinds = set(present_kinds)
        kinds.update(_empty_group_kinds(resources, state, visual_catalog))
        kinds = sorted(kinds, key=lambda value: kind_label(value).casefold())
        return system_folder + [{
            'node_type': 'group',
            'label': kind_label(kind),
            'resource_kind': kind,
            'parent_path': list(parent_path),
            'has_children': kind in present_kinds,
        } for kind in kinds]

    kind = state.get('resource_kind')
    if not isinstance(kind, str) or not kind:
        raise ProviderNavigatorError('navigator resource kind is required')
    # An object has children when some other object's path extends its path and that object either names no
    # navigator parent or names this one. Indexing every proper prefix of every path once answers that for each
    # object by lookup (scanning all objects for each object made a group of thousands quadratic).
    child_of_any = set()
    child_of_named = set()
    for other in prepared:
        other_path = tuple(other['_navigator_path'])
        if len(other_path) < 2:
            continue
        other_native = resource_native(other['_source'])
        named = 'navigator_parent_resource_id' in other_native
        for size in range(1, len(other_path)):
            if not named:
                child_of_any.add(other_path[:size])
            elif isinstance(other_native['navigator_parent_resource_id'], str):
                # Resource identities are text, so any other kind of value can never name an object.
                child_of_named.add((other_path[:size],
                                    other_native['navigator_parent_resource_id']))
    values = []
    for item in prepared:
        path = tuple(item['_navigator_path'])
        if not belongs_to_parent(item):
            continue
        if item['resource_kind'] != kind or len(path) != len(
            parent_path
        ) + 1 or path[:len(parent_path)] != parent_path:
            continue
        has_children = (path in child_of_any or
                        (path, item['resource_id']) in child_of_named)
        has_children = has_children or bool(_empty_group_kinds(
            resources, {**state, 'scope': 'resource',
                        'resource_id': item['resource_id']}, visual_catalog))
        values.append({
            'node_type': 'resource',
            'label': item['display_name'],
            'resource_kind': kind,
            'resource_id': item['resource_id'],
            'display_path': list(path),
            'has_children': has_children,
            'resource': item['_source'],
        })
    return sorted(
        values,
        key=lambda item: (item['label'].casefold(), item['resource_id']),
    )


def _empty_group_kinds(resources, state, catalog):
    """Use declared provider parent kinds, never create fictional resources."""
    if not catalog or state.get('object_scope') == 'system':
        return set()
    objects = catalog.get('objects', [])
    declared = {item['resource_kind'] for item in objects}
    parent = next((item for item in resources if item['resource_id'] ==
                   state.get('resource_id')), None)
    if parent and resource_native(parent).get('system_object'):
        return set()
    parent_kind = parent['resource_kind'] if parent else state.get('scope')
    engine_id = catalog.get('engine_id')
    omitted_server_kinds = (
        _SERVER_SCOPED_SECURITY_KINDS.get(engine_id, frozenset())
        if parent_kind == 'database' and not _is_server_navigator_state(state)
        else frozenset()
    )
    result = set()
    for item in objects:
        if item['resource_kind'] in omitted_server_kinds:
            continue
        parents = item.get('navigator', {}).get('parent_kinds', [])
        # Namespace-capable engines place relations under their namespaces,
        # not additionally under the database fallback.
        if parent_kind == 'database' and any(
                kind in parents and kind in declared
                for kind in ('schema', 'sql-schema')):
            continue
        if parent_kind not in parents:
            continue
        if any(op.get('operation_id') == 'create' and
               op.get('native_supported') is not False
               for op in item.get('operations', [])):
            result.add(item['resource_kind'])
    return result


# The native fields the tree reads to decide structure. Everything else in a resource (properties, DDL, statistics)
# is only needed when an object is opened, so the tree is built from a projection of the provider's raw listing and
# only the objects it actually shows are validated and redacted in full. A field the navigator starts to read must be
# added here; the tree comparison tool (tools/development/demo_tree_snapshot.py) shows any difference.
NAVIGATION_NATIVE_KEYS = (
    'system_object', 'navigator_parent_resource_id', 'navigator_scope', 'scope', 'level', 'path', 'database_name',
)


def navigation_projection(resource):
    """The part of a provider resource the tree uses, with its names redacted like an admitted resource's."""
    from pgadmin.cdeadmin.security.redaction import redact_text
    native = resource_native(resource)
    projected = {
        'resource_id': resource.get('resource_id'),
        'resource_kind': resource.get('resource_kind'),
        'display_name': redact_text(resource['display_name']) if isinstance(
            resource.get('display_name'), str) else resource.get('display_name'),
        'display_path': [redact_text(part) if isinstance(part, str) else part
                         for part in resource['display_path']]
        if isinstance(resource.get('display_path'), list) else resource.get('display_path'),
        'native': {key: native[key] for key in NAVIGATION_NATIVE_KEYS if key in native},
    }
    extensions = resource.get('extensions')
    if isinstance(extensions, dict):
        kept = {}
        for name, extension in extensions.items():
            if not isinstance(extension, dict):
                continue
            part = {}
            if isinstance(extension.get('native'), dict):
                part['native'] = {key: extension['native'][key] for key in ('path', 'database_name')
                                  if key in extension['native']}
            if name == 'cdeadmin' and 'navigator_scope' in extension:
                part['navigator_scope'] = extension['navigator_scope']
            kept[name] = part
        projected['extensions'] = kept
    return projected


def resource_native(resource):
    """Read native metadata from a raw client or admitted provider DTO."""
    if isinstance(resource.get('native'), dict):
        return resource['native']
    for value in resource.get('extensions', {}).values():
        if isinstance(value, dict) and isinstance(value.get('native'), dict):
            return value['native']
    return {}


def resource_operation_allowed(resource, operation_id):
    """Honor an explicit provider-owned operation subset for this object."""
    if not isinstance(resource, Mapping):
        return True
    administration = resource_native(resource).get('administration')
    if administration is None:
        return True
    if not isinstance(administration, Mapping):
        return False
    allowed = administration.get('allowed_operations')
    return allowed is None or (
        isinstance(allowed, (list, tuple)) and operation_id in allowed)


def _prepared_resources(resources, state):
    values = []
    for source in resources:
        if not isinstance(source, dict):
            raise ProviderNavigatorError('provider resource is invalid')
        resource_id = source.get('resource_id')
        kind = source.get('resource_kind')
        name = source.get('display_name')
        path = source.get('display_path')
        if not all(isinstance(item, str) and item for item in (
            resource_id, kind, name
        )) or not isinstance(path, list) or not all(
            isinstance(item, str) and item for item in path
        ):
            raise ProviderNavigatorError(
                'provider resource presentation is invalid'
            )
        values.append({
            'resource_id': resource_id,
            'resource_kind': kind,
            'display_name': name,
            'display_path': list(path),
            '_source': source,
        })

    prefix = _database_prefix(values, state)
    database_prefixes = [
        (tuple(item['display_path']), item['resource_kind'])
        for item in values
        if item['resource_kind'] in {'database', 'attached-database'} and
        item['display_path'] and tuple(item['display_path']) != tuple(prefix)
    ]
    prepared = []
    for item in values:
        path = item['display_path']
        if prefix and resource_native(item['_source']).get('navigator_scope') != 'server':
            if path[:len(prefix)] != prefix:
                owner = next((kind for database_path, kind in
                              database_prefixes if tuple(
                                  path[:len(database_path)]
                              ) == database_path), None)
                if owner == 'database':
                    continue
            else:
                path = path[len(prefix):]
        if not path or item['resource_kind'] in {'server', 'database'}:
            continue
        prepared.append({**item, '_navigator_path': path})
    normalized_paths = {}
    for item in sorted(prepared, key=lambda value: len(
            value['_navigator_path'])):
        path = tuple(item['_navigator_path'])
        ancestors = [
            path[:index] for index in range(1, len(path))
            if path[:index] in normalized_paths
        ]
        parent = normalized_paths[max(ancestors, key=len)] if ancestors else ()
        normalized_paths[path] = (*parent, path[-1])
        item['_navigator_path'] = list(normalized_paths[path])
    return prepared


def _database_prefix(resources, state):
    if _is_server_navigator_state(state):
        servers = [
            item['display_path'] for item in resources
            if item['resource_kind'] == 'server'
        ]
        if not servers:
            return []
        prefix = min(servers, key=len)
        if not any(
            item['resource_kind'] != 'server' and
            len(item['display_path']) > len(prefix) and
            item['display_path'][:len(prefix)] == prefix
            for item in resources
        ):
            return []
        return prefix
    candidates = {
        value for value in (
            state.get('database'), state.get('display_name')
        ) if isinstance(value, str) and value
    }
    database = state.get('database')
    if isinstance(database, str) and database:
        candidates.add(PurePath(database).name)
    matches = [
        item for item in resources
        if item['resource_kind'] == 'database' and (
            item['display_name'] in candidates or
            (
                item['display_path'] and
                item['display_path'][-1] in candidates
            ) or
            _native_database_identity(item).intersection(candidates)
        )
    ]
    if not matches:
        return []
    prefix = min(
        (item['display_path'] for item in matches), key=len
    )
    # Some providers return endpoint-wide paths prefixed by the database;
    # others (including Firebird) return paths already relative to the
    # selected database.  A matching database resource alone is not proof
    # that its path is a prefix.  Strip it only when it actually owns at
    # least one longer provider path.
    if not any(
        item['resource_kind'] not in {'server', 'database'} and
        len(item['display_path']) > len(prefix) and
        item['display_path'][:len(prefix)] == prefix
        for item in resources
    ):
        return []
    return prefix


def _collapsed_database_owner_ids(resources, state):
    """Admit native children of the database hidden by database scope."""
    values = [{
        'resource_kind': item.get('resource_kind'),
        'display_name': item.get('display_name'),
        'display_path': item.get('display_path'),
        '_source': item,
    } for item in resources]
    prefix = _database_prefix(values, state)
    if not prefix:
        return set()
    return {
        item['resource_id'] for item in resources
        if item.get('resource_kind') == 'database' and
        item.get('display_path') == prefix
    }


def _native_database_identity(item):
    """Return provider-declared database names used only for path ownership.

    Embedded providers may expose a native schema name such as ``main`` while
    the retained database target is a filesystem path.  The provider's native
    metadata is authoritative for joining those identities; the common
    navigator does not infer this relationship from an engine ID.
    """
    source = item.get('_source') or {}
    payloads = []
    native = source.get('native')
    if isinstance(native, dict):
        payloads.append(native)
    extensions = source.get('extensions')
    if isinstance(extensions, dict):
        for extension in extensions.values():
            if not isinstance(extension, dict):
                continue
            native = extension.get('native')
            if isinstance(native, dict):
                payloads.append(native)
    values = set()
    for payload in payloads:
        for key in ('path', 'database_name'):
            path = payload.get(key)
            if isinstance(path, str) and path:
                values.add(path)
                values.add(PurePath(path).name)
    return values


def _resource_exists(resources, resource_id, path):
    return any(
        item['resource_id'] == resource_id and
        tuple(item['_navigator_path']) == path
        for item in resources
    )


__all__ = (
    'ProviderNavigatorError', 'database_entries',
    'decode_navigator_state', 'encode_navigator_state', 'kind_label',
    'is_loopback_server', 'resource_children', 'server_display_name',
    'NAVIGATION_NATIVE_KEYS', 'navigation_projection',
)
