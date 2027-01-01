##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Thin authenticated workspace orchestration over common CDEadmin services.

The facade does not interpret query text, provider operation state,
cancellation outcome, or transaction finality. Those values remain owned by
the endpoint provider and are returned as opaque contract presentations.
"""

from __future__ import annotations

import logging
import base64
import contextlib
import copy
import hashlib
import json
import threading
import time

from pgadmin.cdeadmin.resources import ResourcePage, ResourceRef
from pgadmin.cdeadmin.visual_admin.provider import (
    VisualAdminAccessError,
    VisualAdminExecutionError,
)
from pgadmin.cdeadmin.visual_admin.operational_workspace import (
    build_operational_workspace,
)
from pgadmin.cdeadmin.grid_contract import workspace_grid_contract


APP_EXTENSION_KEY = 'cdeadmin_provider_workspace'
LOGGER = logging.getLogger(__name__)


class ProviderWorkspaceError(RuntimeError):
    """A provider endpoint workspace request cannot be admitted."""


def endpoint_descriptor_bundle(endpoint):
    """Resolve declarations by the endpoint's registered profile, never a UI engine branch."""
    from flask import current_app, has_app_context
    from ..ui_descriptors import APP_EXTENSION_KEY, UIDescriptorService
    descriptors = ((current_app.extensions.get(APP_EXTENSION_KEY)
                    if has_app_context() else None) or UIDescriptorService())
    profile_id = ((endpoint or {}).get('identity') or {}).get('profile_id')
    for engine_id in descriptors.engine_ids():
        bundle = descriptors.engine(engine_id)
        if profile_id in bundle['capabilities'].get('profiles', ()):
            return bundle
    return None


def sql_builder_declaration(endpoint):
    """The matched engine's structured SQL-builder declaration, if any."""
    bundle = endpoint_descriptor_bundle(endpoint)
    return bundle['capabilities'].get('sql_builder') or None if bundle else None


def database_workspace_tool_tabs(endpoint):
    """Database workspace entry points declared in the endpoint's engine bundle.

    Navigation metadata only; native calls still authorize independently.
    """
    bundle = endpoint_descriptor_bundle(endpoint)
    return sorted({
        tool['arguments']['tab']
        for tool in (bundle or {}).get('tools', ())
        if tool.get('scope') == 'database'
        and tool.get('handler') == 'open_workspace'
        and isinstance(tool.get('arguments', {}).get('tab'), str)
        and tool['arguments']['tab']
    })



def _collect_columnar_page(pages, result):
    """Keep each page of a columnar result once, by its row offset (a finished result repeats its last description)."""
    if not result or result.get('result_kind') != 'columnar':
        return
    payload = result.get('payload') or {}
    if payload.get('has_page') is False and not (result.get('schema') or {}).get('columns'):
        return
    pages.setdefault((payload.get('result_set_index', 0), payload.get('row_offset', 0)), result)


def _columnar_rows(pages, result, engine):
    """The columns and rows of a columnar result, read from the pages gathered while polling (AN-DS-10)."""
    payload = result.get('payload') or {}
    if payload.get('error'):
        error = payload['error']
        raise ProviderWorkspaceError(f"the query failed: {error.get('message') or error}")
    ordered = [pages[key] for key in sorted(pages)]
    last = [page for page in ordered if (page.get('payload') or {}).get('result_set_index', 0) == (
        (ordered[-1].get('payload') or {}).get('result_set_index', 0))] if ordered else []
    if not last:
        return {'columns': [], 'rows': []}
    described = (last[0].get('schema') or {}).get('columns', [])
    columns = [c.get('name') if isinstance(c, dict) else str(c) for c in described]
    types = [(c.get('native_type') or c.get('type') or '') if isinstance(c, dict) else '' for c in described]
    rows = [tuple(row) for page in last for row in (page.get('payload') or {}).get('rows', [])]
    return {'columns': columns, 'rows': rows, 'types': types}

class ProviderWorkspaceService:
    """Mount explorer, studio and typed results for one endpoint."""

    def __init__(
        self, endpoint_service, resource_service, studio_service,
        result_service, semantic_model_service=None, operation_bus=None,
        report_delivery_service=None, report_scheduler_service=None,
    ):
        self.endpoint_service = endpoint_service
        self.resource_service = resource_service
        self.studio_service = studio_service
        self.result_service = result_service
        self.semantic_model_service = semantic_model_service
        self.bi_service = None
        self.bi_alert_service = None
        self.bi_embed_service = None
        self.operation_bus = operation_bus
        self.report_delivery_service = report_delivery_service
        self.report_scheduler_service = report_scheduler_service
        from ..providers.firebird.events import EventSubscriptions
        self.firebird_events = EventSubscriptions()
        from ..providers.firebird.trace_sessions import TraceSessions
        self.firebird_traces = TraceSessions()
        self._semantic_executions = {}
        self._semantic_lock = threading.RLock()
        from pgadmin.cdeadmin.providers.firebird.recovery_groups import (
            RecoveryGroups,
        )
        self.firebird_recovery_groups = RecoveryGroups(
            operation_bus.store if operation_bus is not None else None)

    def firebird_recovery_action(
            self, server, action, request, resolve_server):
        """Resolve each participant under the authenticated route's owner."""
        from pgadmin.cdeadmin.providers.firebird.provider import (
            FirebirdProvider,
        )
        from pgadmin.cdeadmin.providers.firebird.recovery_groups import (
            RecoveryGroupError, inspect_participant, participant_binding,
        )
        owner = self._principal_id(server)
        groups = self.firebird_recovery_groups
        if getattr(getattr(server, 'endpoint_profile', None), 'profile_id',
                   None) not in {'firebird-native', 'firebird-embedded'}:
            raise RecoveryGroupError('Select a Firebird recovery workspace')

        def resolve(selection):
            participant = resolve_server(selection['server_id'])
            if participant is None or self._principal_id(participant) != owner:
                raise RecoveryGroupError('Participant endpoint is unavailable')
            context, endpoint, _root = self.endpoint_service.workspace(
                participant,
                database_target_id=selection['database_target_id'])
            provider = self.endpoint_service.provider_registry.resolve(
                context).instance
            if not isinstance(provider, FirebirdProvider) or (
                    context.profile_id not in {
                        'firebird-native', 'firebird-embedded'}):
                raise RecoveryGroupError('Select a verified Firebird endpoint')
            route = endpoint['route']
            binding = participant_binding(context, route)
            identity, observation = inspect_participant(
                provider, route, selection['transaction_id'])

            def execute(decision):
                values = {
                    'transaction_id': selection['transaction_id'],
                    'confirmation': selection['transaction_id'],
                    'database_confirmation': route['database'],
                    'coordinator_reviewed': True,
                }
                result = provider.client.run_limbo_operation(
                    {'route': route}, decision + '_limbo_local', values)
                try:
                    self.resource_service.invalidate(context)
                except Exception as error:
                    # A failed explorer refresh cannot erase a native receipt.
                    result['workspace_follow_up'] = {
                        'refresh_required': True,
                        'error_type': type(error).__name__,
                    }
                return result

            def dispatch(decision):
                # Re-resolve immediately before each native call: earlier
                # participants may have taken time or changed authorization.
                latest = resolve(selection)
                if latest['binding'] != binding or (
                        latest['database_identity'] != identity):
                    raise RecoveryGroupError(
                        'Participant changed before dispatch')
                return latest['execute'](decision)

            return {'database': route['database'],
                    'server_name': participant.name, 'binding': binding,
                    'database_identity': identity, 'observation': observation,
                    'dispatch': dispatch, 'execute': execute}

        coordinator = int(server.id)
        if action == 'firebird_recovery_preview':
            return groups.preview(request, owner, coordinator, resolve)
        if action == 'firebird_recovery_apply':
            return groups.apply(request, owner, coordinator, resolve)
        if action == 'firebird_recovery_status' and isinstance(request, dict):
            return groups.get(request.get('group_id'), owner, coordinator)
        raise RecoveryGroupError('Recovery action is unavailable')

    def registration_workspace(self, server):
        """Read local endpoint configuration without native verification.

        The authenticated workspace route enforces endpoint ownership. This
        response admits no native resources, sessions, or capabilities.
        """
        catalog = self.endpoint_service.route_catalog(server)
        return {'endpoint_registration': {
            'display_name': server.name,
            'is_password_saved': bool(getattr(server, 'save_password', False)),
            'forms': catalog['server_forms'],
            'primary_route': (catalog['routes'][0]
                              if catalog['routes'] else None),
        }}

    def bootstrap(
        self, server, database_target_id=Ellipsis,
        focused_operation_id=None,
    ):
        from .firebird_editor import languages as editor_languages
        if database_target_id == 'cdeadmin-server-scope':
            database_target_id = None
        context, endpoint, root = self.endpoint_service.workspace(
            server, database_target_id=database_target_id
        )
        binding = self.endpoint_service.provider_registry.resolve(context)
        describe_admin = getattr(
            binding.instance, 'visual_admin_descriptor', None
        )
        visual_admin = describe_admin() if callable(describe_admin) else None
        service_targets = self._service_workspace_targets(
            context, root, visual_admin, server, database_target_id,
            focused_operation_id,
        )
        if service_targets is None:
            page = self.resource_service.list_page(
                context, root, page_size=500,
                provider_route=endpoint['route'],
            ).to_dict()
        else:
            page = ResourcePage(
                parent=ResourceRef(
                    context.endpoint_id, root['resource_id']
                ),
                generation=root['generation'],
                items=service_targets,
                next_cursor=None,
                total_count=len(service_targets),
            ).to_dict()
        describe_engine_contract = getattr(
            binding.instance, 'engine_contract_descriptor', None
        )
        engine_contracts = (
            describe_engine_contract()
            if callable(describe_engine_contract) else {
                'schema': 'cdeadmin.engine-contract-activation.v1',
                'state': 'blocked',
                'dialect': {
                    'state': 'blocked',
                    'reason': 'provider_exact_dialect_contract_absent',
                },
                'metrics': {
                    'state': 'blocked',
                    'reason': 'provider_exact_metrics_contract_absent',
                },
            }
        )
        route_catalog = self.endpoint_service.route_catalog(server)
        endpoint_display_name = getattr(
            server, 'name', root.get('display_name', 'Endpoint')
        )
        from pgadmin.cdeadmin.visual_admin.navigation_design import navigation_design
        native_navigation = navigation_design(
            root.get('engine_id') or (visual_admin or {}).get('engine_id'),
            context.profile_id)
        return {
            'native_navigation': native_navigation,
            'endpoint': {
                'endpoint_id': context.endpoint_id,
                'display_name': endpoint_display_name,
                'mode': context.mode,
                'experience_family': context.experience_family,
                'provider_id': context.provider_id,
                'provider_version': context.provider_version,
                'profile_id': context.profile_id,
                'profile_version': context.profile_version,
                'runtime_verification_state': (
                    context.runtime_verification_state
                ),
                'verified_runtime_family': (
                    context.verified_runtime_family
                ),
                'verified_runtime_version': (
                    context.verified_runtime_version
                ),
                'route_management_available': bool(
                    getattr(
                        getattr(server, 'endpoint_profile', None),
                        'provider_version', None,
                    )
                ),
            },
            'endpoint_registration': {
                'display_name': endpoint_display_name,
                'is_password_saved': bool(
                    getattr(server, 'save_password', False)
                ),
                'forms': route_catalog['server_forms'],
                'primary_route': (
                    route_catalog['routes'][0]
                    if route_catalog['routes'] else None
                ),
            },
            'languages': editor_languages(self.studio_service.languages(context)),
            # The SQL tab offers the visual SQL builder when the engine
            # declares it (owner direction 2026-11-06, option b).
            'sql_builder': sql_builder_declaration(endpoint) is not None,
            'database_tool_tabs': database_workspace_tool_tabs(endpoint),
            'engine_contracts': engine_contracts,
            'database_targets': self.endpoint_service.database_catalog(
                server
            ),
            'resource_page': page,
            'visual_admin': visual_admin,
            'grid_workspace': workspace_grid_contract(
                context, binding.instance, visual_admin,
            ),
            'operational_workspace': (
                build_operational_workspace(
                    visual_admin, page.get('items', [])
                ) if visual_admin is not None else None
            ),
            'semantic_models': (
                {
                    'capabilities': self._semantic_capabilities(
                        binding.instance
                    ),
                    'items': self.semantic_model_service.list(
                        self._principal_id(server), context.endpoint_id
                    ),
                    'delivery': self.report_delivery_service.catalog()
                    if self.report_delivery_service is not None else {
                        'manual_delivery': False, 'profiles': [],
                        'automatic_scheduling': False,
                    },
                    'scheduler': self.report_scheduler_service.catalog()
                    if self.report_scheduler_service is not None else {
                        'automatic_scheduling': False,
                    },
                    'delegations': self.report_scheduler_service.list_grants(
                        self._principal_id(server), context.endpoint_id
                    ) if self.report_scheduler_service is not None else [],
                } if self.semantic_model_service is not None else {
                    'capabilities': {'designer': False}, 'items': [],
                }
            ),
        }

    def _service_workspace_targets(
        self, context, root, visual_admin, server, database_target_id,
        focused_operation_id,
    ):
        """Build attachment-free targets for provider service tasks."""
        if focused_operation_id is None:
            return None
        if not isinstance(focused_operation_id, str) or not (
                focused_operation_id.strip()):
            raise ProviderWorkspaceError(
                'focused provider operation identity is invalid'
            )
        operation_id = focused_operation_id.strip()
        operation = None
        if isinstance(visual_admin, dict):
            for descriptor in visual_admin.get('objects', []):
                if descriptor.get('resource_kind') != 'database':
                    continue
                operation = next((
                    item for item in descriptor.get('operations', [])
                    if item.get('operation_id') == operation_id
                ), None)
                if operation is not None:
                    break
        if operation is None:
            raise ProviderWorkspaceError(
                'focused provider operation is unavailable'
            )
        if operation.get('workspace_scope') != 'server_service':
            return None
        if (operation.get('target_required') is False and
                database_target_id in (Ellipsis, None, '')):
            # The task owns its explicit server-side target field (for
            # example a recovery shadow). Do not fabricate or attach to a
            # registered database just to render that form.
            return ()
        if not isinstance(database_target_id, str) or not database_target_id:
            raise ProviderWorkspaceError(
                'provider service operation requires a database target'
            )
        catalog = self.endpoint_service.database_catalog(server)
        targets = catalog.get('targets', []) if isinstance(
            catalog, dict
        ) else []
        target = next((
            item for item in targets
            if item.get('target_id') == database_target_id
        ), None)
        if target is None:
            raise ProviderWorkspaceError(
                'provider service database target is unavailable'
            )
        display_name = target['display_name']
        return ({
            'identity': copy.deepcopy(root['identity']),
            'endpoint_id': context.endpoint_id,
            'resource_id': f'database-service-target:{database_target_id}',
            'identity_kind': 'cdeadmin-database-target-id',
            'resource_kind': 'database',
            'model_family': root['model_family'],
            'display_name': display_name,
            'parent_resource_id': root['resource_id'],
            'display_path': [root['display_name'], display_name],
            'authority_path': ['database', display_name],
            'is_virtual': True,
            'generation': root['generation'],
            'capability_ids': [],
            'extensions': {'cdeadmin': {
                'database_target_id': database_target_id,
                'service_scope_only': True,
                'focused_operation_id': operation_id,
            }},
        },)

    def database_target_action(self, server, action, request):
        """Manage server-owned database attachments and refresh resources."""
        request = request or {}
        if not isinstance(request, dict):
            raise ProviderWorkspaceError(
                'database target request must be an object'
            )
        if action == 'database_target_list':
            return self.endpoint_service.database_catalog(server)
        if action == 'database_target_transfer_catalog':
            from ..endpoints.firebird_registration import catalog
            return catalog(self.endpoint_service, server, request.get('target_id'))
        if action == 'database_target_transfer':
            from ..endpoints.firebird_registration import transfer
            return transfer(self.endpoint_service, server, request)
        if action == 'database_target_attach':
            result = self.endpoint_service.attach_database(server, request)
        elif action == 'database_target_activate':
            result = self.endpoint_service.activate_database(
                server, request.get('target_id'), request
            )
        elif action == 'database_target_update':
            result = self.endpoint_service.update_database_target(
                server, request.get('target_id'), request
            )
        elif action == 'database_target_disconnect':
            result = self.endpoint_service.disconnect_database(server)
        elif action == 'database_target_delete':
            result = self.endpoint_service.delete_database_target(
                server, request.get('target_id'), request
            )
        else:
            raise ProviderWorkspaceError(
                'database target action is unavailable'
            )
        context, _endpoint, _root = self.endpoint_service.workspace(server)
        self.resource_service.invalidate(context)
        return result

    def _semantic_capabilities(self, provider):
        capabilities = self.semantic_model_service.capabilities(provider)
        capabilities['scheduled_report_execution'] = bool(
            capabilities.get('execution_available') and
            self.report_scheduler_service is not None and
            self.report_scheduler_service.available
        )
        return capabilities

    def report_scheduler_action(self, server, action, request):
        """Apply authenticated owner actions to unattended report grants."""
        if self.report_scheduler_service is None:
            raise ProviderWorkspaceError(
                'report scheduler service is not initialized'
            )
        if not isinstance(request, dict):
            raise ProviderWorkspaceError(
                'report scheduler request must be an object'
            )
        endpoint = getattr(server, 'endpoint_profile', None)
        if endpoint is None:
            raise ProviderWorkspaceError(
                'report scheduler endpoint is unavailable'
            )
        user_id = self._principal_id(server)
        service = self.report_scheduler_service
        if action == 'report_scheduler_authorize':
            return service.authorize(
                server, request.get('model_id'), request.get('report_id'),
                request.get('expires_in_days', 30),
            )
        if action == 'report_scheduler_revoke':
            return service.revoke(
                user_id, endpoint.id, request.get('report_id')
            )
        if action == 'report_scheduler_list':
            return {'items': service.list_grants(
                user_id, endpoint.id
            )}
        if action == 'report_scheduler_occurrences':
            return {'items': service.occurrences(
                user_id, endpoint.id, request.get('report_id')
            )}
        if action == 'report_scheduler_cancel':
            return service.cancel(
                user_id, endpoint.id,
                request.get('occurrence_id'),
            )
        raise ProviderWorkspaceError(
            'report scheduler action is unavailable'
        )

    def deliver_result(self, server, request):
        """Deliver a bounded export under the authenticated endpoint owner."""
        if self.report_delivery_service is None:
            raise ProviderWorkspaceError(
                'report delivery service is not initialized'
            )
        if not isinstance(request, dict) or set(request) != {
                'request_key', 'result_id', 'format', 'profile_id', 'target'}:
            raise ProviderWorkspaceError('result delivery request is invalid')
        context, _endpoint, _root = self.endpoint_service.workspace(server)
        exported = self.result_service.export(
            request.get('result_id'), request.get('format'),
            endpoint_id=context.endpoint_id,
        )
        content = exported.pop('content')
        export_format = request.get('format')
        return self.report_delivery_service.deliver(
            self._principal_id(server), context.endpoint_id, {
                **request, 'content': content,
                'media_type': self._export_media_type(export_format),
                'filename': (
                    f"cdeadmin-result-{request.get('result_id')}."
                    f'{export_format}'
                ),
            }
        )

    def list_result_deliveries(self, server):
        """Return secret-free durable delivery occurrences for this owner."""
        if self.report_delivery_service is None:
            raise ProviderWorkspaceError(
                'report delivery service is not initialized'
            )
        context, _endpoint, _root = self.endpoint_service.workspace(server)
        return {'items': self.report_delivery_service.list(
            self._principal_id(server), context.endpoint_id
        )}

    def native_administrator(self, server):
        """Whether the provider says the connected account administers the engine (the equivalent
        of a superuser). A provider with no such check, or any failure, answers no."""
        try:
            context, endpoint, _root = self.endpoint_service.workspace(server)
            instance = self.endpoint_service.provider_registry.resolve(context).instance
            probe = getattr(instance, 'is_native_administrator', None)
            return bool(callable(probe) and probe({'_provider_route': endpoint['route']}))
        except Exception:
            return False

    def resource_page(self, server, request):
        """Return the next generation-bound root navigator page."""
        if not isinstance(request, dict):
            raise ProviderWorkspaceError(
                'resource page request must be an object'
            )
        if set(request).difference({
                'continuation', 'generation', 'database_target_id'}):
            raise ProviderWorkspaceError(
                'resource page request contains unsupported fields'
            )
        continuation = request.get('continuation')
        generation = request.get('generation')
        database_target_id = request.get('database_target_id', Ellipsis)
        if database_target_id == 'cdeadmin-server-scope':
            database_target_id = None
        if continuation is not None and not isinstance(continuation, str):
            raise ProviderWorkspaceError(
                'resource page continuation must be text'
            )
        if generation is not None and not isinstance(generation, str):
            raise ProviderWorkspaceError(
                'resource page generation must be text'
            )
        context, endpoint, root = self.endpoint_service.workspace(
            server, database_target_id=database_target_id,
        )
        return self.resource_service.list_page(
            context, root, page_size=500, cursor=continuation,
            expected_generation=generation,
            provider_route=endpoint['route'],
        ).to_dict()

    def navigator_snapshot(self, server, database_target_id=Ellipsis):
        """Return the complete bounded resource set for one tree branch.

        Tree navigation is independently scoped per retained database.  It
        never changes the endpoint's active Data Studio database.
        """
        if database_target_id == 'cdeadmin-server-scope':
            database_target_id = None
        context, endpoint, root = self.endpoint_service.workspace(
            server, database_target_id=database_target_id,
        )
        binding = self.endpoint_service.provider_registry.resolve(context)
        describe_admin = getattr(
            binding.instance, 'visual_admin_descriptor', None
        )
        if hasattr(self.resource_service, 'list_all_readonly'):
            generation, resources_tuple = self.resource_service.list_all_readonly(
                context, root, provider_route=endpoint['route'],
            )
            resources = list(resources_tuple)
        else:
            page = self.resource_service.list_page(
                context, root, page_size=500,
                provider_route=endpoint['route'],
            ).to_dict()
            resources = list(page['items'])
            continuation = page.get('next_cursor')
            generation = page['generation']
            while continuation is not None:
                page = self.resource_service.list_page(
                    context, root, page_size=500, cursor=continuation,
                    expected_generation=generation,
                    provider_route=endpoint['route'],
                ).to_dict()
                resources.extend(page['items'])
                continuation = page.get('next_cursor')
        return {
            'generation': generation,
            'resources': resources,
            'visual_admin': (
                describe_admin() if callable(describe_admin) else None
            ),
        }

    def tree_snapshot(self, server, database_target_id=Ellipsis):
        """The resource set for one tree branch, validated and redacted only for what the tree shows.

        Same scoping as ``navigator_snapshot``, but ``resources`` are projections of what the navigator reads and
        ``admit(resource_id)`` returns the fully admitted resource for a node that will be sent to the browser.
        An explorer service without lazy listing falls back to the complete admitted set.
        """
        if not hasattr(self.resource_service, 'list_navigation'):
            snapshot = self.navigator_snapshot(server, database_target_id=database_target_id)
            by_id = {item['resource_id']: item for item in snapshot['resources']}
            return {**snapshot, 'admit': by_id.__getitem__}
        if database_target_id == 'cdeadmin-server-scope':
            database_target_id = None
        context, endpoint, root = self.endpoint_service.workspace(
            server, database_target_id=database_target_id,
        )
        binding = self.endpoint_service.provider_registry.resolve(context)
        describe_admin = getattr(
            binding.instance, 'visual_admin_descriptor', None
        )
        generation, projections, admit = self.resource_service.list_navigation(
            context, root, provider_route=endpoint['route'],
        )
        return {
            'generation': generation,
            'resources': list(projections),
            'admit': admit,
            'visual_admin': (
                describe_admin() if callable(describe_admin) else None
            ),
        }

    def refresh_resources(self, server, request):
        """Refresh only this endpoint's resource generation."""
        if not isinstance(request, dict) or set(request).difference({
                'generation', 'database_target_id'}):
            raise ProviderWorkspaceError(
                'resource refresh request is invalid'
            )
        generation = request.get('generation')
        database_target_id = request.get('database_target_id', Ellipsis)
        if not isinstance(generation, str) or not generation:
            raise ProviderWorkspaceError(
                'resource refresh generation is required'
            )
        context, endpoint, root = self.endpoint_service.workspace(
            server, database_target_id=database_target_id,
        )
        # Verify the caller's generation before invalidating. A stale browser
        # must reopen or reconcile instead of refreshing a newer tree.
        self.resource_service.list_page(
            context, root, page_size=1,
            expected_generation=generation,
            provider_route=endpoint['route'],
        )
        self.resource_service.invalidate(context)
        return self.resource_service.list_page(
            context, root, page_size=500,
            provider_route=endpoint['route'],
        ).to_dict()

    def mariadb_server_catalog(self, server, request):
        from ..providers.mysql_family.provider import MariaDBPilotProvider
        from .firebird_catalog_export import build_export, MAX_BYTES
        if not isinstance(request, dict) or set(request) - {'targets', 'include_system'}:
            raise ProviderWorkspaceError('Invalid MariaDB server catalog request')
        self._principal_id(server)
        if getattr(getattr(server, 'endpoint_profile', None), 'profile_id', None) != 'mariadb-native':
            raise ProviderWorkspaceError('Select an owned native MariaDB server')
        targets, include_system = request.get('targets', []), request.get('include_system', True)
        if (not isinstance(targets, list) or len(targets) > 32 or any(not isinstance(value, str) or not value for value in targets) or
                len(targets) != len(set(targets)) or type(include_system) is not bool):
            raise ProviderWorkspaceError('Select at most 32 distinct registered database targets')
        registered = self.endpoint_service.database_catalog(server)['targets']
        if not set(targets) <= {item['target_id'] for item in registered}:
            raise ProviderWorkspaceError('Database expansion requires owned registered targets')
        context, endpoint, _root = self.endpoint_service.workspace(server)
        provider = self.endpoint_service.provider_registry.resolve(context).instance
        if context.profile_id != 'mariadb-native' or not isinstance(provider, MariaDBPilotProvider):
            raise ProviderWorkspaceError('Select a native MariaDB endpoint')
        try:
            captured = provider.capture_server_catalog(endpoint['route'])
            result = build_export(captured['resources'], endpoint_id=str(context.endpoint_id),
                target_id='server:' + captured['server_uid'], generation=captured['generation'],
                include_system=include_system, refreshed=True, engine='mariadb')
            result.update(server_uid=captured['server_uid'], registered_targets=[{key: item.get(key)
                for key in ('target_id', 'database', 'display_name')} for item in registered], databases=[])
            for target in targets:
                database = self.mariadb_catalog(server, {'database_target_id': target, 'include_system': include_system})
                if database['server_uid'] != captured['server_uid']:
                    raise ValueError('Database capture reported another native server UID')
                result['databases'].append({'target_id': target, 'capture': database})
                if len(json.dumps(result, ensure_ascii=False).encode('utf8')) > MAX_BYTES:
                    raise ValueError('Server/database SBN collection exceeds 8 MiB; select a smaller batch')
            if len(json.dumps(result, ensure_ascii=False).encode('utf8')) > MAX_BYTES:
                raise ValueError('Server SBN collection exceeds 8 MiB')
            return result
        except ValueError as error:
            raise ProviderWorkspaceError(str(error)) from None

    def _mariadb_catalog_context(self, server, target):
        from ..providers.mysql_family.provider import MariaDBPilotProvider
        self._principal_id(server)
        if (getattr(getattr(server, 'endpoint_profile', None), 'profile_id', None) != 'mariadb-native' or
                not isinstance(target, str) or not target):
            raise ProviderWorkspaceError('Select an owned native MariaDB database target')
        context, endpoint, _root = self.endpoint_service.workspace(server, database_target_id=target)
        matches = [item for item in self.endpoint_service.database_catalog(server)['targets']
                   if item['target_id'] == target]
        if (context.profile_id != 'mariadb-native' or len(matches) != 1 or not matches[0].get('database') or
                matches[0]['database'] != endpoint['route'].get('database')):
            raise ProviderWorkspaceError('Registered MariaDB database identity changed')
        provider = self.endpoint_service.provider_registry.resolve(context).instance
        if not isinstance(provider, MariaDBPilotProvider):
            raise ProviderWorkspaceError('Select a native MariaDB endpoint')
        return context, endpoint, provider

    def mariadb_data_capture(self, server, request):
        if not isinstance(request, dict) or set(request) - {'database_target_id', 'resource_id', 'mode', 'row_limit', 'expected_server_uid'}:
            raise ProviderWorkspaceError('Invalid MariaDB relation data request')
        context, endpoint, provider = self._mariadb_catalog_context(server, request.get('database_target_id'))
        try:
            return provider.capture_data(endpoint['route'], request.get('resource_id'),
                endpoint_id=str(context.endpoint_id), target_id=request['database_target_id'], expected_server_uid=request.get('expected_server_uid'),
                mode=request.get('mode', 'sample'), row_limit=request.get('row_limit', 100))
        except ValueError as error:
            raise ProviderWorkspaceError(str(error)) from None

    def mariadb_native_metadata(self, server, request):
        from .firebird_catalog_import import read_catalog
        from .mariadb_sql_export import build_metadata
        if not isinstance(request, dict) or set(request) != {'database_target_id', 'source'}:
            raise ProviderWorkspaceError('Invalid native MariaDB metadata export request')
        try:
            target = request['database_target_id']
            context, endpoint, provider = self._mariadb_catalog_context(server, target)
            document = read_catalog(request['source'], engine='mariadb')
            if (document['provenance']['endpoint_id'] != context.endpoint_id or
                    document['provenance']['database_target_id'] != target):
                raise ValueError('Document belongs to another endpoint or database')
            metadata = build_metadata(document)
            if metadata['database'] != endpoint['route'].get('database'):
                raise ValueError('Native metadata names another registered database')
            if metadata.get('native_encoding_required'):
                metadata = provider.encode_native_metadata(endpoint['route'], metadata)
            return metadata
        except ValueError as error:
            raise ProviderWorkspaceError(str(error)) from None

    def mariadb_catalog(self, server, request, *, compare=False):
        from .firebird_catalog_export import build_export
        from .firebird_catalog_import import read_catalog, compare_catalogs
        if not isinstance(request, dict) or set(request) - {
                'database_target_id', 'include_system', 'resource_id', 'source'}:
            raise ProviderWorkspaceError('Invalid MariaDB catalog request')
        try:
            target = request.get('database_target_id')
            context, endpoint, provider = self._mariadb_catalog_context(server, target)
            include_system = request.get('include_system', False)
            if type(include_system) is not bool:
                raise ValueError('Invalid system-object selection')
            resource_id = request.get('resource_id')
            if resource_id is not None and (not isinstance(resource_id, str) or not resource_id):
                raise ValueError('Invalid native object selection')
            document = read_catalog(request.get('source'), engine='mariadb') if compare else None
            if document and (document['provenance']['endpoint_id'] != context.endpoint_id or
                             document['provenance']['database_target_id'] != target):
                raise ValueError('Document belongs to another endpoint or database')
            captured = provider.capture_catalog(endpoint['route'], include_system=include_system)
            result = build_export(captured['resources'], endpoint_id=context.endpoint_id,
                target_id=target, generation=captured['generation'], resource_id=resource_id,
                include_system=include_system, refreshed=True, engine='mariadb', native_model=compare)
            if compare:
                return compare_catalogs(document, result)
            result['server_uid'] = captured['resources'][0]['native']['catalog_row']['server_uid']
            result['objects'] = [{'resource_id': item['resource_id'], 'name': item['display_name'],
                'kind': item['resource_kind'], 'path': item['display_path']} for item in captured['resources']]
            return result
        except ValueError as error:
            raise ProviderWorkspaceError(str(error)) from None

    def _mysql_catalog_context(self, server, target):
        from ..providers.mysql_family.provider import MySQLPilotProvider
        self._principal_id(server)
        if (getattr(getattr(server, 'endpoint_profile', None), 'profile_id', None) != 'mysql-native' or
                not isinstance(target, str) or not target):
            raise ProviderWorkspaceError('Select an owned native MySQL database target')
        context, endpoint, _root = self.endpoint_service.workspace(server, database_target_id=target)
        matches = [item for item in self.endpoint_service.database_catalog(server)['targets']
                   if item['target_id'] == target]
        if (context.profile_id != 'mysql-native' or len(matches) != 1 or not matches[0].get('database') or
                matches[0]['database'] != endpoint['route'].get('database')):
            raise ProviderWorkspaceError('Registered MySQL database identity changed')
        provider = self.endpoint_service.provider_registry.resolve(context).instance
        if not isinstance(provider, MySQLPilotProvider):
            raise ProviderWorkspaceError('Select a native MySQL endpoint')
        return context, endpoint, provider

    def mysql_server_catalog(self, server, request):
        from ..providers.mysql_family.provider import MySQLPilotProvider
        from .firebird_catalog_export import build_export, MAX_BYTES
        if not isinstance(request, dict) or set(request) - {'targets', 'include_system', 'spatial_reference_ids'}:
            raise ProviderWorkspaceError('Invalid MySQL server catalog request')
        self._principal_id(server)
        if getattr(getattr(server, 'endpoint_profile', None), 'profile_id', None) != 'mysql-native':
            raise ProviderWorkspaceError('Select an owned native MySQL server')
        targets, include_system = request.get('targets', []), request.get('include_system', True)
        if (not isinstance(targets, list) or len(targets) > 32 or any(not isinstance(value, str) or not value for value in targets) or
                len(targets) != len(set(targets)) or type(include_system) is not bool):
            raise ProviderWorkspaceError('Select at most 32 distinct registered database targets')
        registered = self.endpoint_service.database_catalog(server)['targets']
        if not set(targets) <= {item['target_id'] for item in registered}:
            raise ProviderWorkspaceError('Database expansion requires owned registered targets')
        context, endpoint, _root = self.endpoint_service.workspace(server)
        provider = self.endpoint_service.provider_registry.resolve(context).instance
        if context.profile_id != 'mysql-native' or not isinstance(provider, MySQLPilotProvider):
            raise ProviderWorkspaceError('Select a native MySQL endpoint')
        try:
            from ..providers.mysql_family.mysql_server_catalog import spatial_ids
            selection = spatial_ids(request.get('spatial_reference_ids', []))
            captured = provider.capture_server_catalog(endpoint['route'], spatial_reference_ids=selection) if selection else provider.capture_server_catalog(endpoint['route'])
            result = build_export(captured['resources'], endpoint_id=str(context.endpoint_id),
                target_id='server:' + captured['server_uuid'], generation=captured['generation'],
                include_system=include_system, refreshed=True, engine='mysql')
            result.update(server_uuid=captured['server_uuid'], registered_targets=[{key: item.get(key)
                for key in ('target_id', 'database', 'display_name')} for item in registered], databases=[])
            for target in targets:
                database = self.mysql_catalog(server, {'database_target_id': target, 'include_system': include_system})
                if database['server_uuid'] != captured['server_uuid']:
                    raise ValueError('Database capture reported another native server UUID')
                result['databases'].append({'target_id': target, 'capture': database})
                if len(json.dumps(result, ensure_ascii=False).encode('utf8')) > MAX_BYTES:
                    raise ValueError('Server/database SBN collection exceeds 8 MiB; select a smaller batch')
            if len(json.dumps(result, ensure_ascii=False).encode('utf8')) > MAX_BYTES:
                raise ValueError('Server SBN collection exceeds 8 MiB')
            return result
        except ValueError as error:
            raise ProviderWorkspaceError(str(error)) from None

    def _mariadb_server_context(self, server):
        from ..providers.mysql_family.provider import MariaDBPilotProvider
        self._principal_id(server)
        if getattr(getattr(server, 'endpoint_profile', None), 'profile_id', None) != 'mariadb-native':
            raise ProviderWorkspaceError('Select an owned native MariaDB server')
        context, endpoint, _ = self.endpoint_service.workspace(server)
        provider = self.endpoint_service.provider_registry.resolve(context).instance
        if context.profile_id != 'mariadb-native' or not isinstance(provider, MariaDBPilotProvider):
            raise ProviderWorkspaceError('Select a native MariaDB endpoint')
        return context, endpoint, provider

    def mariadb_server_plan(self, server, request):
        from .firebird_catalog_import import read_catalog
        from .firebird_catalog_export import build_export
        from .mariadb_server_plan import plan
        if not isinstance(request, dict) or set(request) != {'baseline', 'source'}:
            raise ProviderWorkspaceError('Server preview requires baseline and desired SBN')
        context, endpoint, provider = self._mariadb_server_context(server)
        try:
            baseline, desired = [read_catalog(request[key], engine='mariadb') for key in ('baseline', 'source')]
            if any(document['provenance']['endpoint_id'] != str(context.endpoint_id) for document in (baseline, desired)):
                raise ValueError('Server SBN belongs to another registered endpoint')
            acquired = provider.capture_server_catalog(endpoint['route'])
            live = build_export(acquired['resources'], endpoint_id=str(context.endpoint_id),
                target_id='server:' + acquired['server_uid'], generation=acquired['generation'],
                include_system=True, refreshed=True, engine='mariadb', native_model=True)
            result = plan(baseline, desired, live)
            result['endpoint_id'] = str(context.endpoint_id)
            return result
        except ValueError as error:
            raise ProviderWorkspaceError(str(error)) from None

    def mariadb_server_application(self, server, action, request):
        from dataclasses import asdict
        from .mariadb_server_apply import MariaDBServerApplications
        from .firebird_schema_plan import digest
        from .firebird_catalog_import import read_catalog
        from ..operations.store import JsonOperationStore
        if not isinstance(request, dict):
            raise ProviderWorkspaceError('Invalid server application request')
        context, endpoint, provider = self._mariadb_server_context(server)
        provider._require('administer', 'resource')
        provider._require('execute')
        store = getattr(self.operation_bus, 'store', None)
        if not isinstance(store, JsonOperationStore):
            raise ProviderWorkspaceError('Server application requires durable receipt storage')
        applications = MariaDBServerApplications(str(store.path) + '.mariadb-server-applications.json')
        owner = self._principal_id(server)
        binding = digest({'context': asdict(context), 'route': endpoint['route'], 'scope': 'mariadb-server'})
        try:
            if action == 'review':
                if set(request) != {'baseline', 'source', 'execution_sha256'}:
                    raise ValueError('Invalid server review request')
                preview = self.mariadb_server_plan(server, {key: value for key, value in request.items() if key != 'execution_sha256'})
                if preview['execution_sha256'] != request['execution_sha256']:
                    raise ValueError('Displayed native server plan changed; preview again')
                return applications.review(preview, read_catalog(request['baseline'], engine='mariadb'),
                    read_catalog(request['source'], engine='mariadb'), owner, binding)
            if action == 'receipts' and not request:
                return {'receipts': applications.recent(owner, binding)}
            if action == 'receipt' and set(request) == {'review_id'}:
                return applications.get(request['review_id'], owner, binding)
            if action != 'apply':
                raise ValueError('Invalid server application action')
            def execute(record, operation):
                fresh_context, fresh_endpoint, fresh_provider = self._mariadb_server_context(server)
                if digest({'context': asdict(fresh_context), 'route': fresh_endpoint['route'], 'scope': 'mariadb-server'}) != binding:
                    raise ValueError('Server registration changed before dispatch')
                result = fresh_provider.apply_server_operation(fresh_endpoint['route'], record, operation)
                if result['state'] != 'not_dispatched':
                    try:
                        self.resource_service.invalidate(fresh_context)
                    except Exception as error:
                        result['explorer_refresh_error_type'] = type(error).__name__
                return result
            return applications.apply(request, owner, binding, execute)
        except ValueError as error:
            raise ProviderWorkspaceError(str(error)) from None

    def _mysql_server_context(self, server):
        from ..providers.mysql_family.provider import MySQLPilotProvider
        self._principal_id(server)
        if getattr(getattr(server, 'endpoint_profile', None), 'profile_id', None) != 'mysql-native':
            raise ProviderWorkspaceError('Select an owned native MySQL server')
        context, endpoint, _ = self.endpoint_service.workspace(server)
        provider = self.endpoint_service.provider_registry.resolve(context).instance
        if context.profile_id != 'mysql-native' or not isinstance(provider, MySQLPilotProvider):
            raise ProviderWorkspaceError('Select a native MySQL endpoint')
        return context, endpoint, provider

    def mysql_server_plan(self, server, request):
        from .firebird_catalog_import import read_catalog
        from .firebird_catalog_export import build_export
        from .mysql_server_plan import plan, spatial_selection
        if not isinstance(request, dict) or set(request) != {'baseline', 'source'}:
            raise ProviderWorkspaceError('Server preview requires baseline and desired SBN')
        context, endpoint, provider = self._mysql_server_context(server)
        try:
            baseline, desired = [read_catalog(request[key], engine='mysql') for key in ('baseline', 'source')]
            if any(document['provenance']['endpoint_id'] != str(context.endpoint_id) for document in (baseline, desired)):
                raise ValueError('Server SBN belongs to another registered endpoint')
            selection = spatial_selection(baseline, desired)
            acquired = provider.capture_server_catalog(endpoint['route'], spatial_reference_ids=selection) if selection else provider.capture_server_catalog(endpoint['route'])
            live = build_export(acquired['resources'], endpoint_id=str(context.endpoint_id),
                target_id='server:' + acquired['server_uuid'], generation=acquired['generation'],
                include_system=True, refreshed=True, engine='mysql', native_model=True)
            result = plan(baseline, desired, live)
            result['endpoint_id'] = str(context.endpoint_id)
            return result
        except ValueError as error:
            raise ProviderWorkspaceError(str(error)) from None

    def mysql_server_application(self, server, action, request):
        from dataclasses import asdict
        from .mysql_server_apply import MySQLServerApplications
        from .firebird_schema_plan import digest
        from .firebird_catalog_import import read_catalog
        from ..operations.store import JsonOperationStore
        if not isinstance(request, dict):
            raise ProviderWorkspaceError('Invalid server application request')
        context, endpoint, provider = self._mysql_server_context(server)
        provider._require('administer', 'resource')
        provider._require('execute')
        store = getattr(self.operation_bus, 'store', None)
        if not isinstance(store, JsonOperationStore):
            raise ProviderWorkspaceError('Server application requires durable receipt storage')
        applications = MySQLServerApplications(str(store.path) + '.mysql-server-applications.json')
        owner = self._principal_id(server)
        binding = digest({'context': asdict(context), 'route': endpoint['route'], 'scope': 'mysql-server'})
        try:
            if action == 'review':
                if set(request) != {'baseline', 'source', 'execution_sha256'}:
                    raise ValueError('Invalid server review request')
                preview = self.mysql_server_plan(server, {key: value for key, value in request.items() if key != 'execution_sha256'})
                if preview['execution_sha256'] != request['execution_sha256']:
                    raise ValueError('Displayed native server plan changed; preview again')
                return applications.review(preview, read_catalog(request['baseline'], engine='mysql'),
                    read_catalog(request['source'], engine='mysql'), owner, binding)
            if action == 'receipts' and not request:
                return {'receipts': applications.recent(owner, binding)}
            if action == 'receipt' and set(request) == {'review_id'}:
                return applications.get(request['review_id'], owner, binding)
            if action != 'apply':
                raise ValueError('Invalid server application action')
            def execute(record, operation):
                fresh_context, fresh_endpoint, fresh_provider = self._mysql_server_context(server)
                if digest({'context': asdict(fresh_context), 'route': fresh_endpoint['route'], 'scope': 'mysql-server'}) != binding:
                    raise ValueError('Server registration changed before dispatch')
                result = fresh_provider.apply_server_operation(fresh_endpoint['route'], record, operation)
                if result['state'] != 'not_dispatched':
                    try:
                        self.resource_service.invalidate(fresh_context)
                    except Exception as error:
                        result['explorer_refresh_error_type'] = type(error).__name__
                return result
            return applications.apply(request, owner, binding, execute)
        except ValueError as error:
            raise ProviderWorkspaceError(str(error)) from None

    def mysql_schema_plan(self, server, request, *, validate=False):
        from .firebird_catalog_export import build_export
        from .firebird_catalog_import import read_catalog
        from .mysql_schema_plan import plan
        if not isinstance(request, dict) or set(request)-{'database_target_id', 'baseline', 'source','execution'} or not {'database_target_id','baseline','source'}<=set(request):
            raise ProviderWorkspaceError('Native MySQL preview requires baseline and desired SBN')
        target = request.get('database_target_id')
        context, endpoint, provider = self._mysql_catalog_context(server, target)
        try:
            baseline = read_catalog(request['baseline'], engine='mysql')
            desired = read_catalog(request['source'], engine='mysql')
            for document in (baseline, desired):
                if (document['provenance']['endpoint_id'] != str(context.endpoint_id) or
                        document['provenance']['database_target_id'] != target):
                    raise ValueError('Document belongs to another endpoint or registered database')
            captured = provider.capture_catalog(endpoint['route'])
            live = build_export(captured['resources'], endpoint_id=str(context.endpoint_id), target_id=target,
                generation=captured['generation'], refreshed=True, engine='mysql', native_model=True)
            result = plan(baseline, desired, live,execution=request.get('execution'))
            if result['ready_for_review'] and (request.get('execution') or {}).get('method')=='pt-online-schema-change':
                from ..providers.mysql_online_copy import admission
                connection=provider.client._connect({'route':{**endpoint['route'],'autocommit':True}})
                try:
                    from .mysql_online_replicas import admission as admit_replicas
                    replicas=admit_replicas(self,self._principal_id(server),request['execution'].get('replicas',[]),result['server_uuid'])
                    result['operations'][0]['copy_admission']=admission(connection,result,replicas=replicas)
                finally:provider.client._discard_failed_session(connection)
                from .firebird_schema_plan import digest
                result['execution_sha256']=digest(result['operations'])
            if validate:
                result.update(provider.validate_schema_plan(endpoint['route'], result))
            return result
        except ValueError as error:
            raise ProviderWorkspaceError(str(error)) from None

    def mysql_relational_review(self, server, request):
        from .firebird_relational_review import handoff
        if (not isinstance(request, dict) or not {'database_target_id', 'original', 'snapshot'} <= set(request) or
                set(request) - {'database_target_id', 'original', 'snapshot', 'allow_new_columns', 'allow_column_renames', 'allow_foreign_keys'} or
                type(request.get('allow_new_columns', False)) is not bool or
                type(request.get('allow_column_renames', False)) is not bool or
                type(request.get('allow_foreign_keys', False)) is not bool):
            raise ProviderWorkspaceError('Original and edited MySQL relational designs and boolean column admission are required')
        catalog = self.mysql_catalog(server, {'database_target_id': request['database_target_id']})
        try:
            return handoff(catalog['snapshot'], request['original'], request['snapshot'], engine='mysql',
                           allow_new_columns=request.get('allow_new_columns', False),
                           allow_column_renames=request.get('allow_column_renames', False),
                           allow_foreign_keys=request.get('allow_foreign_keys', False))
        except (ValueError, TypeError, KeyError) as error:
            raise ProviderWorkspaceError(str(error)) from None

    def mysql_schema_application(self, server, action, request):
        from dataclasses import asdict
        from .mysql_schema_apply import MySQLSchemaApplications
        from .firebird_schema_plan import digest
        from .firebird_catalog_import import read_catalog
        from ..operations.store import JsonOperationStore
        if not isinstance(request, dict):
            raise ProviderWorkspaceError('Invalid MySQL application request')
        target = request.get('database_target_id')
        context, endpoint, provider = self._mysql_catalog_context(server, target)
        provider._require('administer', 'resource')
        store = getattr(self.operation_bus, 'store', None)
        if not isinstance(store, JsonOperationStore):
            raise ProviderWorkspaceError('Native application requires durable receipt storage')
        applications = MySQLSchemaApplications(str(store.path) + '.mysql-schema-applications.json')
        owner = self._principal_id(server)
        binding = digest({'context': asdict(context), 'route': endpoint['route'], 'target': target})
        try:
            if action == 'mysql_schema_review':
                if set(request)-{'baseline', 'source', 'execution_sha256', 'database_target_id','execution'} or not {'baseline','source','execution_sha256','database_target_id'}<=set(request):
                    raise ValueError('Invalid MySQL schema review request')
                preview = self.mysql_schema_plan(server, {key: value for key, value in request.items()
                    if key != 'execution_sha256'}, validate=True)
                if preview['execution_sha256'] != request['execution_sha256']:
                    raise ValueError('The displayed plan changed; preview native changes again')
                return applications.review(preview, read_catalog(request['baseline'], engine='mysql'),
                    read_catalog(request['source'], engine='mysql'), owner, binding, target)
            if action == 'mysql_schema_receipt':
                if set(request) != {'review_id', 'database_target_id'} or not isinstance(request['review_id'], str):
                    raise ValueError('Invalid MySQL schema receipt request')
                return applications.get(request['review_id'], owner, binding)
            if action != 'mysql_schema_apply':
                raise ValueError('Unknown MySQL schema application action')
            reviewed=applications.get(request.get('review_id'),owner,binding)
            if any(op.get('execution') for op in reviewed['plan']['operations']):
                raise ValueError('Dispatch controlled table ALTER through its asynchronous SBN job')
            def execute(record):
                result = provider.apply_schema_review(endpoint['route'], record)
                if result['state'] != 'not_dispatched':
                    try:
                        self.resource_service.invalidate(context)
                        result['explorer_invalidated'] = True
                    except Exception as error:
                        result.update(explorer_invalidated=False, refresh_error_type=type(error).__name__)
                return result
            return applications.apply({key: value for key, value in request.items()
                if key != 'database_target_id'}, owner, binding, execute)
        except (ValueError, RecursionError) as error:
            raise ProviderWorkspaceError(str(error)) from None

    def mysql_online_ddl(self, server, operation, request):
        from .mysql_online_service import action
        from ..sdk.relational import RelationalClientError
        from mysql.connector import Error as NativeError
        try:return action(self,server,operation,request)
        except ValueError as error:raise ProviderWorkspaceError(str(error)) from None
        except (RelationalClientError,NativeError,KeyError,TypeError):
            raise ProviderWorkspaceError('Controlled ALTER input or native connection admission is unavailable') from None

    def mariadb_schema_plan(self, server, request, *, validate=False):
        from .firebird_catalog_export import build_export
        from .firebird_catalog_import import read_catalog
        from .mariadb_schema_plan import plan
        if not isinstance(request, dict) or set(request) != {'database_target_id', 'baseline', 'source'}:
            raise ProviderWorkspaceError('Native MariaDB preview requires baseline and desired SBN')
        target = request.get('database_target_id')
        context, endpoint, provider = self._mariadb_catalog_context(server, target)
        try:
            baseline = read_catalog(request['baseline'], engine='mariadb')
            desired = read_catalog(request['source'], engine='mariadb')
            for document in (baseline, desired):
                if (document['provenance']['endpoint_id'] != str(context.endpoint_id) or
                        document['provenance']['database_target_id'] != target):
                    raise ValueError('Document belongs to another endpoint or registered database')
            captured = provider.capture_catalog(endpoint['route'])
            live = build_export(captured['resources'], endpoint_id=str(context.endpoint_id), target_id=target,
                generation=captured['generation'], refreshed=True, engine='mariadb', native_model=True)
            result = plan(baseline, desired, live)
            if validate:
                result.update(provider.validate_schema_plan(endpoint['route'], result))
            return result
        except ValueError as error:
            raise ProviderWorkspaceError(str(error)) from None

    def mariadb_schema_application(self, server, action, request):
        from dataclasses import asdict
        from .mariadb_schema_apply import MariaDBSchemaApplications
        from .firebird_schema_plan import digest
        from .firebird_catalog_import import read_catalog
        from ..operations.store import JsonOperationStore
        if not isinstance(request, dict):
            raise ProviderWorkspaceError('Invalid MariaDB application request')
        target = request.get('database_target_id')
        context, endpoint, provider = self._mariadb_catalog_context(server, target)
        provider._require('administer', 'resource')
        store = getattr(self.operation_bus, 'store', None)
        if not isinstance(store, JsonOperationStore):
            raise ProviderWorkspaceError('Native application requires durable receipt storage')
        applications = MariaDBSchemaApplications(str(store.path) + '.mariadb-schema-applications.json')
        owner = self._principal_id(server)
        binding = digest({'context': asdict(context), 'route': endpoint['route'], 'target': target})
        try:
            if action == 'mariadb_schema_review':
                if set(request) != {'baseline', 'source', 'execution_sha256', 'database_target_id'}:
                    raise ValueError('Invalid MariaDB schema review request')
                preview = self.mariadb_schema_plan(server, {key: value for key, value in request.items()
                    if key != 'execution_sha256'}, validate=True)
                if preview['execution_sha256'] != request['execution_sha256']:
                    raise ValueError('The displayed plan changed; preview native changes again')
                return applications.review(preview, read_catalog(request['baseline'], engine='mariadb'),
                    read_catalog(request['source'], engine='mariadb'), owner, binding, target)
            if action == 'mariadb_schema_receipt':
                if set(request) != {'review_id', 'database_target_id'} or not isinstance(request['review_id'], str):
                    raise ValueError('Invalid MariaDB schema receipt request')
                return applications.get(request['review_id'], owner, binding)
            if action != 'mariadb_schema_apply':
                raise ValueError('Unknown MariaDB schema application action')
            def execute(record):
                result = provider.apply_schema_review(endpoint['route'], record)
                if result['state'] != 'not_dispatched':
                    try:
                        self.resource_service.invalidate(context)
                        result['explorer_invalidated'] = True
                    except Exception as error:
                        result.update(explorer_invalidated=False, refresh_error_type=type(error).__name__)
                return result
            if request.get('maintenance_window_confirmed') is not True:
                raise ValueError('Confirm an exclusive DDL maintenance window before applying')
            return applications.apply({key: value for key, value in request.items()
                if key not in {'database_target_id', 'maintenance_window_confirmed'}}, owner, binding, execute)
        except (ValueError, RecursionError) as error:
            raise ProviderWorkspaceError(str(error)) from None

    def mariadb_relational_review(self, server, request):
        from .firebird_relational_review import handoff
        if (not isinstance(request, dict) or not {'database_target_id', 'original', 'snapshot'} <= set(request) or
                set(request) - {'database_target_id', 'original', 'snapshot', 'allow_new_columns', 'allow_column_renames', 'allow_foreign_keys', 'allow_temporal_history'} or
                type(request.get('allow_new_columns', False)) is not bool or
                type(request.get('allow_column_renames', False)) is not bool or
                type(request.get('allow_foreign_keys', False)) is not bool or
                type(request.get('allow_temporal_history', False)) is not bool):
            raise ProviderWorkspaceError('Original and edited MariaDB relational designs and boolean column admission are required')
        catalog = self.mariadb_catalog(server, {'database_target_id': request['database_target_id']})
        try:
            return handoff(catalog['snapshot'], request['original'], request['snapshot'], engine='mariadb',
                           allow_new_columns=request.get('allow_new_columns', False),
                           allow_column_renames=request.get('allow_column_renames', False),
                           allow_foreign_keys=request.get('allow_foreign_keys', False),
                allow_temporal_history=request.get('allow_temporal_history', False))
        except (ValueError, TypeError, KeyError) as error:
            raise ProviderWorkspaceError(str(error)) from None

    def mariadb_test_data(self, server, request):
        from .firebird_catalog_export import build_export
        from .mariadb_test_data import generate, template
        if not isinstance(request, dict) or set(request) - {'database_target_id', 'recipe'}:
            raise ProviderWorkspaceError('Invalid MariaDB test-data request')
        target = request.get('database_target_id')
        context, endpoint, provider = self._mariadb_catalog_context(server, target)
        try:
            captured = provider.capture_catalog(endpoint['route'])
            model = build_export(captured['resources'], endpoint_id=str(context.endpoint_id), target_id=target,
                generation=captured['generation'], refreshed=True, engine='mariadb', native_model=True)
            return generate(model, request['recipe']) if 'recipe' in request else template(model)
        except ValueError as error:
            raise ProviderWorkspaceError(str(error)) from None

    def mariadb_recipe_asset(self, server, action, request):
        from .assets import ProjectAssetError
        from .mysql_recipe_assets import MySQLRecipeAssets
        from sqlalchemy.exc import IntegrityError
        from sqlalchemy.orm.exc import StaleDataError
        if not isinstance(request, dict):
            raise ProviderWorkspaceError('Invalid MariaDB recipe request')
        context, _endpoint, _provider = self._mariadb_catalog_context(server, request.get('database_target_id'))
        assets = self.firebird_design_assets.assets
        try:
            if action == 'save':
                # Validate native identities and generators without executing the script.
                self.mariadb_test_data(server, {'database_target_id': request.get('database_target_id'), 'recipe': request.get('recipe')})
            return MySQLRecipeAssets(assets, engine='mariadb').apply(self._principal_id(server), {
                'endpoint_id': str(context.endpoint_id), 'database_target_id': request['database_target_id']}, action, request)
        except ProjectAssetError as error:
            raise ProviderWorkspaceError(str(error)) from None
        except (IntegrityError, StaleDataError):
            assets.repository.rollback()
            raise ProviderWorkspaceError('Recipe changed concurrently; reload before saving') from None

    def mariadb_data_plan(self, server, request):
        from .mariadb_data_import import preview
        from .firebird_catalog_export import build_export
        if not isinstance(request, dict) or set(request) - {'database_target_id', 'source', 'table', 'allow_nontransactional'}:
            raise ProviderWorkspaceError('Invalid native data import request')
        target = request.get('database_target_id')
        context, endpoint, provider = self._mariadb_catalog_context(server, target)
        provider._require('data_write', 'resource')
        try:
            acquired = provider.capture_catalog(endpoint['route'])
            live = build_export(acquired['resources'], endpoint_id=str(context.endpoint_id), target_id=target,
                generation=acquired['generation'], refreshed=True, engine='mariadb', native_model=True)
            return preview(request.get('source'), live, table=request.get('table'),
                allow_nontransactional=request.get('allow_nontransactional', False),
                node=getattr(self, 'ddn_node', 'node'))
        except ValueError as error:
            raise ProviderWorkspaceError(str(error)) from None

    def mariadb_data_application(self, server, action, request):
        from dataclasses import asdict
        from .mariadb_data_import import MariaDBDataApplications
        from .firebird_schema_plan import digest
        from ..operations.store import JsonOperationStore
        if not isinstance(request, dict):
            raise ProviderWorkspaceError('Invalid native data application request')
        target = request.get('database_target_id')
        context, endpoint, provider = self._mariadb_catalog_context(server, target)
        provider._require('data_write', 'resource')
        provider._require('execute')
        store = getattr(self.operation_bus, 'store', None)
        if not isinstance(store, JsonOperationStore):
            raise ProviderWorkspaceError('Data imports require durable receipt storage')
        applications = MariaDBDataApplications(str(store.path) + '.mariadb-data-imports.json')
        owner = self._principal_id(server)
        binding = digest({'context': asdict(context), 'route': endpoint['route'], 'target': target})
        try:
            if action == 'review':
                if set(request) - {'database_target_id', 'source', 'table', 'allow_nontransactional', 'execution_sha256'}:
                    raise ValueError('Invalid native data review request')
                plan = self.mariadb_data_plan(server, {key: value for key, value in request.items() if key != 'execution_sha256'})
                if request.get('execution_sha256') != plan['execution_sha256']:
                    raise ValueError('Displayed data import changed; preview again')
                return applications.review(plan, owner, binding)
            if action == 'receipts' and set(request) == {'database_target_id'}:
                return {'receipts': applications.recent(owner, binding)}
            if action == 'receipt' and set(request) == {'database_target_id', 'review_id'}:
                return applications.get(request['review_id'], owner, binding)
            if action != 'apply':
                raise ValueError('Invalid native data application action')
            def execute(record):
                result = provider.apply_data_import(endpoint['route'], record)
                if result['state'] != 'not_dispatched':
                    try:
                        self.resource_service.invalidate(context)
                    except Exception as error:
                        result['explorer_refresh_error_type'] = type(error).__name__
                return result
            return applications.apply({key: value for key, value in request.items() if key != 'database_target_id'}, owner, binding, execute)
        except ValueError as error:
            raise ProviderWorkspaceError(str(error)) from None

    def mysql_recipe_asset(self, server, action, request):
        from .assets import ProjectAssetError
        from .mysql_recipe_assets import MySQLRecipeAssets
        from sqlalchemy.exc import IntegrityError
        from sqlalchemy.orm.exc import StaleDataError
        if not isinstance(request, dict):
            raise ProviderWorkspaceError('Invalid MySQL recipe request')
        context, _endpoint, _provider = self._mysql_catalog_context(server, request.get('database_target_id'))
        assets = self.firebird_design_assets.assets
        try:
            if action == 'save':
                # Validate native identities and generators without executing the script.
                self.mysql_test_data(server, {'database_target_id': request.get('database_target_id'), 'recipe': request.get('recipe')})
            return MySQLRecipeAssets(assets).apply(self._principal_id(server), {
                'endpoint_id': str(context.endpoint_id), 'database_target_id': request['database_target_id']}, action, request)
        except ProjectAssetError as error:
            raise ProviderWorkspaceError(str(error)) from None
        except (IntegrityError, StaleDataError):
            assets.repository.rollback()
            raise ProviderWorkspaceError('Recipe changed concurrently; reload before saving') from None

    def mysql_data_plan(self, server, request):
        from .mysql_data_import import preview
        from .firebird_catalog_export import build_export
        if not isinstance(request, dict) or set(request) - {'database_target_id', 'source', 'table', 'allow_nontransactional'}:
            raise ProviderWorkspaceError('Invalid native data import request')
        target = request.get('database_target_id')
        context, endpoint, provider = self._mysql_catalog_context(server, target)
        provider._require('data_write', 'resource')
        try:
            acquired = provider.capture_catalog(endpoint['route'])
            live = build_export(acquired['resources'], endpoint_id=str(context.endpoint_id), target_id=target,
                generation=acquired['generation'], refreshed=True, engine='mysql', native_model=True)
            return preview(request.get('source'), live, table=request.get('table'),
                allow_nontransactional=request.get('allow_nontransactional', False),
                node=getattr(self, 'ddn_node', 'node'))
        except ValueError as error:
            raise ProviderWorkspaceError(str(error)) from None

    def mysql_data_application(self, server, action, request):
        from dataclasses import asdict
        from .mysql_data_import import MySQLDataApplications
        from .firebird_schema_plan import digest
        from ..operations.store import JsonOperationStore
        if not isinstance(request, dict):
            raise ProviderWorkspaceError('Invalid native data application request')
        target = request.get('database_target_id')
        context, endpoint, provider = self._mysql_catalog_context(server, target)
        provider._require('data_write', 'resource')
        provider._require('execute')
        store = getattr(self.operation_bus, 'store', None)
        if not isinstance(store, JsonOperationStore):
            raise ProviderWorkspaceError('Data imports require durable receipt storage')
        applications = MySQLDataApplications(str(store.path) + '.mysql-data-imports.json')
        owner = self._principal_id(server)
        binding = digest({'context': asdict(context), 'route': endpoint['route'], 'target': target})
        try:
            if action == 'review':
                if set(request) - {'database_target_id', 'source', 'table', 'allow_nontransactional', 'execution_sha256'}:
                    raise ValueError('Invalid native data review request')
                plan = self.mysql_data_plan(server, {key: value for key, value in request.items() if key != 'execution_sha256'})
                if request.get('execution_sha256') != plan['execution_sha256']:
                    raise ValueError('Displayed data import changed; preview again')
                return applications.review(plan, owner, binding)
            if action == 'receipts' and set(request) == {'database_target_id'}:
                return {'receipts': applications.recent(owner, binding)}
            if action == 'receipt' and set(request) == {'database_target_id', 'review_id'}:
                return applications.get(request['review_id'], owner, binding)
            if action != 'apply':
                raise ValueError('Invalid native data application action')
            def execute(record):
                result = provider.apply_data_import(endpoint['route'], record)
                if result['state'] != 'not_dispatched':
                    try:
                        self.resource_service.invalidate(context)
                    except Exception as error:
                        result['explorer_refresh_error_type'] = type(error).__name__
                return result
            return applications.apply({key: value for key, value in request.items() if key != 'database_target_id'}, owner, binding, execute)
        except ValueError as error:
            raise ProviderWorkspaceError(str(error)) from None

    def mysql_test_data(self, server, request):
        from .firebird_catalog_export import build_export
        from .mysql_test_data import generate, template
        if not isinstance(request, dict) or set(request) - {'database_target_id', 'recipe'}:
            raise ProviderWorkspaceError('Invalid MySQL test-data request')
        target = request.get('database_target_id')
        context, endpoint, provider = self._mysql_catalog_context(server, target)
        try:
            captured = provider.capture_catalog(endpoint['route'])
            model = build_export(captured['resources'], endpoint_id=str(context.endpoint_id), target_id=target,
                generation=captured['generation'], refreshed=True, engine='mysql', native_model=True)
            return generate(model, request['recipe']) if 'recipe' in request else template(model)
        except ValueError as error:
            raise ProviderWorkspaceError(str(error)) from None

    def mysql_data_capture(self, server, request):
        if not isinstance(request, dict) or set(request) - {'database_target_id', 'resource_id', 'mode', 'row_limit'}:
            raise ProviderWorkspaceError('Invalid MySQL relation data request')
        context, endpoint, provider = self._mysql_catalog_context(server, request.get('database_target_id'))
        try:
            return provider.capture_data(endpoint['route'], request.get('resource_id'),
                endpoint_id=str(context.endpoint_id), target_id=request['database_target_id'],
                mode=request.get('mode', 'sample'), row_limit=request.get('row_limit', 100))
        except ValueError as error:
            raise ProviderWorkspaceError(str(error)) from None

    def mariadb_design_asset(self, server, action, request):
        from .assets import ProjectAssetError
        from .firebird_design_assets import NativeDesignAssets
        from sqlalchemy.exc import IntegrityError
        from sqlalchemy.orm.exc import StaleDataError
        if not isinstance(request, dict):
            raise ProviderWorkspaceError('Invalid MariaDB design request')
        context, _endpoint, _provider = self._mariadb_catalog_context(server, request.get('database_target_id'))
        assets = self.firebird_design_assets.assets
        try:
            return NativeDesignAssets(assets, engine='mariadb').apply(self._principal_id(server), {
                'endpoint_id': str(context.endpoint_id),
                'database_target_id': request['database_target_id']}, action, request)
        except ProjectAssetError as error:
            raise ProviderWorkspaceError(str(error)) from None
        except (IntegrityError, StaleDataError):
            assets.repository.rollback()
            raise ProviderWorkspaceError('Design storage changed concurrently; reload before saving') from None

    def mysql_design_asset(self, server, action, request):
        from .assets import ProjectAssetError
        from .firebird_design_assets import NativeDesignAssets
        from sqlalchemy.exc import IntegrityError
        from sqlalchemy.orm.exc import StaleDataError
        if not isinstance(request, dict):
            raise ProviderWorkspaceError('Invalid MySQL design request')
        context, _endpoint, _provider = self._mysql_catalog_context(server, request.get('database_target_id'))
        assets = self.firebird_design_assets.assets
        try:
            return NativeDesignAssets(assets, engine='mysql').apply(self._principal_id(server), {
                'endpoint_id': str(context.endpoint_id),
                'database_target_id': request['database_target_id']}, action, request)
        except ProjectAssetError as error:
            raise ProviderWorkspaceError(str(error)) from None
        except (IntegrityError, StaleDataError):
            assets.repository.rollback()
            raise ProviderWorkspaceError('Design storage changed concurrently; reload before saving') from None

    def mysql_native_metadata(self, server, request):
        from .firebird_catalog_import import read_catalog
        from .mysql_sql_export import build_metadata
        if not isinstance(request, dict) or set(request) != {'database_target_id', 'source'}:
            raise ProviderWorkspaceError('Invalid native MySQL metadata export request')
        try:
            target = request['database_target_id']
            context, endpoint, provider = self._mysql_catalog_context(server, target)
            document = read_catalog(request['source'], engine='mysql')
            if (document['provenance']['endpoint_id'] != context.endpoint_id or
                    document['provenance']['database_target_id'] != target):
                raise ValueError('Document belongs to another endpoint or database')
            metadata = build_metadata(document)
            if metadata.get('native_encoding_required'):
                metadata = provider.encode_native_metadata(endpoint['route'], metadata)
            return metadata
        except ValueError as error:
            raise ProviderWorkspaceError(str(error)) from None

    def mysql_catalog(self, server, request, *, compare=False):
        from .firebird_catalog_export import build_export
        from .firebird_catalog_import import read_catalog, compare_catalogs
        if not isinstance(request, dict) or set(request) - {
                'database_target_id', 'include_system', 'resource_id', 'source'}:
            raise ProviderWorkspaceError('Invalid MySQL catalog request')
        try:
            target = request.get('database_target_id')
            context, endpoint, provider = self._mysql_catalog_context(server, target)
            include_system = request.get('include_system', False)
            if type(include_system) is not bool:
                raise ValueError('Invalid system-object selection')
            resource_id = request.get('resource_id')
            if resource_id is not None and (not isinstance(resource_id, str) or not resource_id):
                raise ValueError('Invalid native object selection')
            document = read_catalog(request.get('source'), engine='mysql') if compare else None
            if document and (document['provenance']['endpoint_id'] != context.endpoint_id or
                             document['provenance']['database_target_id'] != target):
                raise ValueError('Document belongs to another endpoint or database')
            captured = provider.capture_catalog(endpoint['route'], include_system=include_system)
            result = build_export(captured['resources'], endpoint_id=context.endpoint_id,
                target_id=target, generation=captured['generation'], resource_id=resource_id,
                include_system=include_system, refreshed=True, engine='mysql', native_model=compare)
            if compare:
                return compare_catalogs(document, result)
            result['server_uuid'] = captured['resources'][0]['native']['catalog_row']['server_uuid']
            result['objects'] = [{'resource_id': item['resource_id'], 'name': item['display_name'],
                'kind': item['resource_kind'], 'path': item['display_path']} for item in captured['resources']]
            return result
        except ValueError as error:
            raise ProviderWorkspaceError(str(error)) from None

    def postgresql_catalog(self, server, request, *, compare=False, plan=False):
        from ..providers.postgresql.provider import PostgreSQLProvider
        from ..providers.postgresql.connection_target import database_oid
        from .firebird_catalog_export import build_export
        from .firebird_catalog_import import read_catalog, compare_catalogs
        if not isinstance(request, dict) or set(request) - {
                'database_target_id', 'include_system', 'resource_id', 'source', 'baseline'}:
            raise ProviderWorkspaceError('Invalid PostgreSQL catalog request')
        try:
            target = request.get('database_target_id')
            if database_oid(target) is None:
                raise ValueError('Select an explicit PostgreSQL database')
            include_system = request.get('include_system', False)
            if type(include_system) is not bool:
                raise ValueError('Invalid system-object selection')
            resource_id = request.get('resource_id')
            if resource_id is not None and (not isinstance(resource_id, str) or not resource_id):
                raise ValueError('Invalid native object selection')
            document = read_catalog(request.get('source'), engine='postgresql') if compare or plan else None
            baseline = read_catalog(request.get('baseline'), engine='postgresql') if plan else None
            context, endpoint, _root = self.endpoint_service.workspace(server, database_target_id=target)
            provider = self.endpoint_service.provider_registry.resolve(context).instance
            if not isinstance(provider, PostgreSQLProvider):
                raise ValueError('Select a native PostgreSQL endpoint')
            for imported in (document, baseline):
                if imported and (imported['provenance']['endpoint_id'] != context.endpoint_id or
                                 imported['provenance']['database_target_id'] != target):
                    raise ValueError('Document belongs to another endpoint or database')
            captured = provider.capture_catalog(endpoint['route'], include_system=include_system)
            result = build_export(captured['resources'], endpoint_id=context.endpoint_id,
                target_id=target, generation=captured['generation'], resource_id=None if plan else resource_id,
                include_system=include_system, refreshed=True, engine='postgresql', native_model=compare or plan)
            if plan:
                from .postgresql_schema_plan import build_plan
                return build_plan(baseline, document, result)
            if compare:
                return compare_catalogs(document, result)
            result['objects'] = [{'resource_id': item['resource_id'], 'name': item['display_name'],
                                  'kind': item['resource_kind'], 'path': item['display_path']}
                                 for item in captured['resources']]
            return result
        except ValueError as error:
            raise ProviderWorkspaceError(str(error)) from None

    def firebird_recipe_asset(self, server, action, request):
        from .assets import ProjectAssetConflict
        from .firebird_recipe_assets import FirebirdRecipeAssets, validate
        from ..providers.firebird.provider import FirebirdProvider
        from sqlalchemy.exc import IntegrityError
        from sqlalchemy.orm.exc import StaleDataError
        if (not isinstance(request, dict) or action not in {'read', 'save'} or
                getattr(getattr(server, 'endpoint_profile', None), 'profile_id', None)
                not in {'firebird-native', 'firebird-embedded'}):
            raise ProviderWorkspaceError('Select a native Firebird recipe scope')
        target = request.get('database_target_id')
        if not isinstance(target, str) or not target or not any(
                item['target_id'] == target for item in
                self.endpoint_service.database_catalog(server)['targets']):
            raise ProviderWorkspaceError('Recipe database registration is unavailable')
        context, endpoint, _root = self.endpoint_service.workspace(server, database_target_id=target)
        provider = self.endpoint_service.provider_registry.resolve(context).instance
        if not isinstance(provider, FirebirdProvider):
            raise ProviderWorkspaceError('Recipe engine differs from the native endpoint')
        provider._require('data_read', 'resource')
        scope = {'endpoint_id': str(context.endpoint_id), 'database_target_id': target}
        assets = self.firebird_design_assets.assets
        try:
            resources = None
            if action == 'save':
                validate(request.get('recipe'), scope)
                resources = provider.list_resources({'route': endpoint['route']})
            return FirebirdRecipeAssets(assets).apply(
                self._principal_id(server), scope, action, request, resources)
        except (IntegrityError, StaleDataError):
            assets.repository.rollback()
            raise ProjectAssetConflict('Recipe changed concurrently; reload before saving') from None

    def native_recipe_asset(self, server, engine, action, request):
        from .assets import ProjectAssetError
        from .mysql_recipe_assets import MySQLRecipeAssets
        from ..providers.postgresql.provider import PostgreSQLProvider
        from ..providers.duckdb.provider import DuckDBPilotProvider
        from ..providers.sqlite.provider import SQLiteProvider
        from sqlalchemy.exc import IntegrityError
        from sqlalchemy.orm.exc import StaleDataError
        providers = {'postgresql': PostgreSQLProvider, 'duckdb': DuckDBPilotProvider,
                     'sqlite': SQLiteProvider}
        if engine not in providers or not isinstance(request, dict):
            raise ProviderWorkspaceError('Invalid native recipe request')
        target = request.get('database_target_id')
        if not isinstance(target, str) or not target:
            raise ProviderWorkspaceError('Select an explicit native database')
        context, _endpoint, _root = self.endpoint_service.workspace(server, database_target_id=target)
        provider = self.endpoint_service.provider_registry.resolve(context).instance
        if not isinstance(provider, providers[engine]):
            raise ProviderWorkspaceError('Recipe engine differs from the native endpoint')
        assets = self.firebird_design_assets.assets
        try:
            if action == 'save':
                getattr(self, engine + '_test_data')(server, {
                    'database_target_id': target, 'recipe': request.get('recipe')})
            return MySQLRecipeAssets(assets, engine=engine).apply(self._principal_id(server), {
                'endpoint_id': str(context.endpoint_id), 'database_target_id': target}, action, request)
        except ProjectAssetError as error:
            raise ProviderWorkspaceError(str(error)) from None
        except (IntegrityError, StaleDataError):
            assets.repository.rollback()
            raise ProviderWorkspaceError('Recipe changed concurrently; reload before saving') from None

    def _native_data_context(self, server, engine, request):
        from ..providers.postgresql.provider import PostgreSQLProvider
        from ..providers.duckdb.provider import DuckDBPilotProvider
        from ..providers.sqlite.provider import SQLiteProvider
        providers = {'postgresql': PostgreSQLProvider, 'duckdb': DuckDBPilotProvider, 'sqlite': SQLiteProvider}
        if engine not in providers or not isinstance(request, dict) or not isinstance(request.get('database_target_id'), str) or not request['database_target_id']:
            raise ProviderWorkspaceError('Select an explicit native data destination')
        context, endpoint, _root = self.endpoint_service.workspace(server, database_target_id=request['database_target_id'])
        provider = self.endpoint_service.provider_registry.resolve(context).instance
        if not isinstance(provider, providers[engine]):
            raise ProviderWorkspaceError('Data import engine differs from the selected endpoint')
        provider.permissions.require('data_write', 'resource')
        provider.permissions.require('execute')
        return context, endpoint, provider

    def native_data_plan(self, server, engine, request):
        from .native_data_import import preview
        context, endpoint, provider = self._native_data_context(server, engine, request)
        if set(request) != {'database_target_id', 'source', 'resource_id'}:
            raise ProviderWorkspaceError('Invalid native data preview request')
        try:
            return preview(provider, endpoint['route'], engine, request['source'], request['resource_id'],
                endpoint_id=str(context.endpoint_id), target_id=request['database_target_id'], node=getattr(self, 'ddn_node', 'node'))
        except (ValueError, TypeError, KeyError) as error:
            raise ProviderWorkspaceError(str(error)) from None

    def native_data_application(self, server, engine, action, request):
        from dataclasses import asdict
        from .native_data_import import NativeDataApplications, apply
        from .firebird_schema_plan import digest
        from ..operations.store import JsonOperationStore
        context, endpoint, provider = self._native_data_context(server, engine, request)
        store = getattr(self.operation_bus, 'store', None)
        if not isinstance(store, JsonOperationStore):
            raise ProviderWorkspaceError('Data imports require durable operation storage')
        applications = NativeDataApplications(str(store.path) + '.' + engine + '-data-imports.json', engine)
        owner = self._principal_id(server)
        binding = digest({'context': asdict(context), 'route': endpoint['route'], 'target': request['database_target_id']})
        try:
            if action == 'review':
                if set(request) != {'database_target_id', 'source', 'resource_id', 'execution_sha256'}:
                    raise ValueError('Invalid native data review request')
                plan = self.native_data_plan(server, engine, {key: value for key, value in request.items() if key != 'execution_sha256'})
                if request['execution_sha256'] != plan['execution_sha256']:
                    raise ValueError('Displayed native data import changed; preview again')
                return applications.review(plan, owner, binding)
            if action == 'receipts' and set(request) == {'database_target_id'}:
                return {'receipts': applications.recent(owner, binding)}
            if action == 'receipt' and set(request) == {'database_target_id', 'review_id'}:
                return applications.get(request['review_id'], owner, binding)
            if action != 'apply': raise ValueError('Invalid native data application action')
            def execute(record):
                outcome = apply(provider, endpoint['route'], engine, record)
                if outcome['state'] != 'not_dispatched':
                    try: self.resource_service.invalidate(context)
                    except Exception as error: outcome['explorer_refresh_error_type'] = type(error).__name__
                return outcome
            return applications.apply({key: value for key, value in request.items() if key != 'database_target_id'}, owner, binding, execute)
        except ValueError as error:
            raise ProviderWorkspaceError(str(error)) from None

    def postgresql_test_data(self, server, request):
        from ..providers.postgresql.provider import PostgreSQLProvider
        from ..providers.postgresql.connection_target import database_oid
        from .firebird_catalog_export import build_export
        from .postgresql_test_data import generate, template
        if not isinstance(request, dict) or set(request) - {'database_target_id', 'recipe'}:
            raise ProviderWorkspaceError('Invalid PostgreSQL test-data request')
        try:
            target = request.get('database_target_id')
            if database_oid(target) is None:
                raise ValueError('Select an explicit PostgreSQL database')
            context, endpoint, _root = self.endpoint_service.workspace(server, database_target_id=target)
            provider = self.endpoint_service.provider_registry.resolve(context).instance
            if not isinstance(provider, PostgreSQLProvider):
                raise ValueError('Select a native PostgreSQL endpoint')
            captured = provider.capture_catalog(endpoint['route'])
            model = build_export(captured['resources'], endpoint_id=context.endpoint_id,
                target_id=target, generation=captured['generation'], engine='postgresql', native_model=True)
            return generate(model, request['recipe']) if 'recipe' in request else template(model)
        except (ValueError, TypeError, KeyError, RecursionError) as error:
            raise ProviderWorkspaceError(str(error)) from None

    def postgresql_data_capture(self, server, request):
        from ..providers.postgresql.provider import PostgreSQLProvider
        from ..providers.postgresql.connection_target import database_oid
        from ..providers.postgresql.data_capture import capture
        if not isinstance(request, dict) or set(request) != {'database_target_id', 'resource_id', 'mode', 'row_limit'}:
            raise ProviderWorkspaceError('Invalid PostgreSQL data capture request')
        try:
            target = request['database_target_id']
            if database_oid(target) is None:
                raise ValueError('Select an explicit PostgreSQL database')
            context, endpoint, _root = self.endpoint_service.workspace(server, database_target_id=target)
            provider = self.endpoint_service.provider_registry.resolve(context).instance
            if not isinstance(provider, PostgreSQLProvider):
                raise ValueError('Select a native PostgreSQL endpoint')
            return capture(provider, endpoint['route'], context.endpoint_id, request['resource_id'],
                           mode=request['mode'], row_limit=request['row_limit'])
        except ValueError as error:
            raise ProviderWorkspaceError(str(error)) from None

    def postgresql_host_tools(self, server, request, *, host_authorized=False):
        from .postgresql_host_tool_service import action
        from ..providers.mysql_family.mysql_binlog_archives import BinlogArchiveError
        from ..sdk.tooling import ProviderToolError
        try:
            return action(self, server, request, host_authorized=host_authorized)
        except (ValueError, OSError, BinlogArchiveError, ProviderToolError) as error:
            raise ProviderWorkspaceError(str(error)) from None

    def postgresql_configuration(self, server, operation, request, *, host_authorized=False):
        from .postgresql_configuration_service import action
        from ..providers.postgresql.continuity import ContinuityError
        try:
            return action(self, server, operation, request, host_authorized=host_authorized)
        except (ValueError, OSError, ContinuityError) as error:
            raise ProviderWorkspaceError(str(error)) from None

    def postgresql_continuity(self, server, operation, request, *, host_authorized=False):
        from .postgresql_continuity_service import action
        from ..providers.postgresql.continuity import ContinuityError
        try:
            return action(self, server, operation, request, host_authorized=host_authorized)
        except ContinuityError as error:
            raise ProviderWorkspaceError(str(error)) from None

    def postgresql_ha(self, server, operation, request, *, host_authorized=False):
        from .postgresql_ha_service import action
        from ..providers.postgresql.continuity import ContinuityError
        try:
            return action(self, server, operation, request, host_authorized=host_authorized)
        except (ValueError, OSError, ContinuityError) as error:
            raise ProviderWorkspaceError(str(error)) from None

    def postgresql_snapshot_orchestration(self, server, operation, request):
        from .postgresql_snapshot_orchestration import snapshot_orchestration_action
        from ..providers.postgresql.continuity import ContinuityError
        try:
            return snapshot_orchestration_action(self, server, operation, request)
        except (ValueError, OSError, ContinuityError) as error:
            raise ProviderWorkspaceError(str(error)) from None

    def postgresql_runtime_capabilities(self, server, request):
        from ..providers.postgresql.runtime_capabilities import inspect_runtime_capabilities
        from .postgresql_snapshot_orchestration import _sql_conn_params
        import psycopg
        req = request if isinstance(request, dict) else {}
        try:
            params = _sql_conn_params(self, server, database_name=req.get('database'))
            with psycopg.connect(**{**params, 'autocommit': True, 'connect_timeout': 10}) as conn:
                return inspect_runtime_capabilities(conn)
        except Exception as error:
            raise ProviderWorkspaceError(str(error)) from None

    def postgresql_ops(self, server, operation, request, *, host_authorized=False):
        from .postgresql_operations_hub import action
        from ..providers.postgresql.continuity import ContinuityError
        try:
            return action(self, server, operation, request or {}, host_authorized=host_authorized)
        except (ValueError, OSError, ContinuityError) as error:
            raise ProviderWorkspaceError(str(error)) from None

    def postgresql_temporary_slots(self,server,operation,request):
        from psycopg import Error as NativeError
        from .postgresql_temporary_slot_service import action
        from ..providers.postgresql.continuity import ContinuityError
        from ..providers.postgresql.provider import PostgreSQLProviderError
        try:return action(self,server,operation,request)
        except (ValueError,ContinuityError,PostgreSQLProviderError) as error:raise ProviderWorkspaceError(str(error)) from None
        except NativeError as error:raise ProviderWorkspaceError('Native temporary-slot admission failed ('+(error.sqlstate or type(error).__name__)+')') from None
        except OSError:raise ProviderWorkspaceError('The owned temporary-slot store or artifact is unavailable') from None

    def postgresql_replication_temporary(self, server, operation, request):
        from psycopg import Error as NativeError
        from ..providers.postgresql.continuity import ContinuityError
        from .postgresql_replication_temporary_service import action
        try:
            return action(self, server, operation, request)
        except (ValueError, ContinuityError) as error:
            raise ProviderWorkspaceError(str(error)) from None
        except NativeError as error:
            raise ProviderWorkspaceError('Native temporary replication admission failed (' +
                (error.sqlstate or type(error).__name__) + ')') from None
        except OSError:
            raise ProviderWorkspaceError('The owned replication resource store is unavailable') from None

    def mysql_spatial(self, server, operation, request):
        from .mysql_spatial_service import action
        from ..providers.mysql_family.mysql_spatial import Error
        from mysql.connector import Error as NativeError
        from ..sdk.relational import RelationalClientError
        try:return action(self,server,operation,request)
        except Error as error:raise ProviderWorkspaceError(str(error)) from None
        except NativeError as error:
            raise ProviderWorkspaceError('Native MySQL spatial inspection failed ('+str(error.errno)+', '+str(error.sqlstate)+')') from None
        except (RelationalClientError,ValueError,TypeError,KeyError):
            raise ProviderWorkspaceError('Native spatial input or observer admission is unavailable') from None

    def mysql_drift(self, server, operation, request):
        from .mysql_drift_service import action
        from ..providers.mysql_family.mysql_drift import Error
        from mysql.connector import Error as NativeError
        from ..sdk.relational import RelationalClientError
        try:return action(self,server,operation,request)
        except Error as error:raise ProviderWorkspaceError(str(error)) from None
        except NativeError as error:
            raise ProviderWorkspaceError('Native MySQL comparison failed ('+str(error.errno)+', '+str(error.sqlstate)+')') from None
        except (RelationalClientError,ValueError,TypeError,KeyError):
            raise ProviderWorkspaceError('Native comparison input or observer admission is unavailable') from None

    def mysql_content_search(self, server, operation, request):
        from .mysql_content_search_service import action
        from ..providers.mysql_family.mysql_content_search import SearchError
        from ..sdk.relational import RelationalClientError
        from mysql.connector import Error as NativeError
        try:
            return action(self, server, operation, request)
        except SearchError as error:
            raise ProviderWorkspaceError(str(error)) from None
        except NativeError as error:
            raise ProviderWorkspaceError('Native MySQL content search failed ('+
                str(error.errno)+', '+str(error.sqlstate)+')') from None
        except (RelationalClientError, ValueError, TypeError, KeyError):
            raise ProviderWorkspaceError('Native content-search input or observer admission is unavailable') from None

    def mysql_workload(self, server, operation, request):
        from .mysql_workload_service import action
        from ..providers.mysql_family.mysql_workload import WorkloadError
        from ..sdk.relational import RelationalClientError
        from mysql.connector import Error as NativeError
        try:
            return action(self, server, operation, request)
        except WorkloadError as error:
            raise ProviderWorkspaceError(str(error)) from None
        except NativeError as error:
            raise ProviderWorkspaceError('Native MySQL workload inspection failed (' +
                str(error.errno) + ', ' + str(error.sqlstate) + ')') from None
        except (RelationalClientError, UnicodeError, ValueError, KeyError, TypeError):
            raise ProviderWorkspaceError('Native workload input, encoding or observer admission is unavailable') from None

    def mysql_host(self, server, operation, request):
        from .mysql_host_service import action
        from ..providers.mysql_family.mysql_host_transport import HostError
        from ..providers.mysql_family.mysql_binlog_archives import BinlogArchiveError
        from ..providers.mysql_family.mysql_clone import CloneError
        from ..sdk.relational import RelationalClientError
        from mysql.connector import Error as NativeError
        try:return action(self, server, operation, request)
        except (HostError, BinlogArchiveError, CloneError) as error:raise ProviderWorkspaceError(str(error)) from None
        except NativeError as error:raise ProviderWorkspaceError('Native MySQL host identity observation failed ('+str(error.errno)+', '+str(error.sqlstate)+')') from None
        except RelationalClientError:raise ProviderWorkspaceError('Native host credential or client admission is unavailable') from None
        except OSError:raise ProviderWorkspaceError('Native host receipt storage is unavailable') from None

    def mysql_utility(self, server, operation, request):
        from .mysql_utility_service import action
        from ..providers.mysql_family.utility_host_worker import UtilityHostError
        from ..sdk.relational import RelationalClientError
        try:
            return action(self, server, operation, request)
        except (UtilityHostError, RelationalClientError) as error:
            raise ProviderWorkspaceError(str(error)) from None
        except OSError:
            raise ProviderWorkspaceError('MySQL utility job storage is unavailable') from None

    def mariadb_utility(self, server, operation, request):
        from .mariadb_utility_service import action
        from ..providers.mysql_family.utility_host_worker import UtilityHostError
        from ..sdk.relational import RelationalClientError
        try:
            return action(self, server, operation, request)
        except (UtilityHostError, RelationalClientError) as error:
            raise ProviderWorkspaceError(str(error)) from None
        except OSError:
            raise ProviderWorkspaceError('MariaDB utility job storage is unavailable') from None

    def mysql_router(self, server, operation, request):
        from .mysql_router_service import action
        from ..providers.mysql_family.mysql_router_transport import HostError
        from ..providers.mysql_family.mysql_router_worker import Refused
        from ..providers.mysql_family.mysql_binlog_archives import BinlogArchiveError
        from ..sdk.relational import RelationalClientError
        from mysql.connector import Error as NativeError
        try:return action(self,server,operation,request)
        except (HostError,Refused,BinlogArchiveError) as error:raise ProviderWorkspaceError(str(error)) from None
        except NativeError as error:raise ProviderWorkspaceError('Native Router source observation failed ('+str(error.errno)+', '+str(error.sqlstate)+')') from None
        except RelationalClientError:raise ProviderWorkspaceError('Native Router credential or client admission is unavailable') from None
        except OSError:raise ProviderWorkspaceError('Native Router receipt storage is unavailable') from None
        except (ValueError,TypeError,KeyError):raise ProviderWorkspaceError('Native Router input or original receipt is unavailable') from None

    def mysql_physical(self, server, operation, request):
        from .mysql_physical_service import action
        from ..providers.mysql_family.mysql_host_transport import HostError
        from ..providers.mysql_family.mysql_binlog_archives import BinlogArchiveError
        from ..providers.mysql_family.mysql_clone import CloneError
        from ..sdk.relational import RelationalClientError
        from mysql.connector import Error as NativeError
        try: return action(self, server, operation, request)
        except (HostError, BinlogArchiveError, CloneError) as error: raise ProviderWorkspaceError(str(error)) from None
        except NativeError as error: raise ProviderWorkspaceError('Native physical source admission failed (' + str(error.errno) + ', ' + str(error.sqlstate) + ')') from None
        except RelationalClientError: raise ProviderWorkspaceError('Native physical database credentials or provider admission are unavailable') from None
        except OSError: raise ProviderWorkspaceError('Native physical receipt storage is unavailable') from None

    def mysql_clone(self, server, operation, request):
        from .mysql_clone_service import action
        from ..providers.mysql_family.mysql_clone import CloneError
        from ..providers.mysql_family.mysql_binlog_archives import BinlogArchiveError
        try:return action(self,server,operation,request)
        except (CloneError,BinlogArchiveError) as error:raise ProviderWorkspaceError(str(error)) from None
        except OSError:raise ProviderWorkspaceError('Native clone receipt or backup protection storage is unavailable') from None

    def mysql_instance_backup(self, server, operation, request):
        from .mysql_instance_backup_service import action
        from ..sdk.tooling import ProviderToolError
        from ..sdk.relational import RelationalClientError
        from ..providers.mysql_family.mysql_binlog_archives import BinlogArchiveError
        try: return action(self, server, operation, request)
        except (BinlogArchiveError, ProviderToolError, RelationalClientError) as error: raise ProviderWorkspaceError(str(error)) from None
        except OSError: raise ProviderWorkspaceError('Native instance backup storage is unavailable') from None

    def mysql_instance_restore(self, server, operation, request):
        from .mysql_instance_restore_service import action
        from ..sdk.tooling import ProviderToolError
        from ..sdk.relational import RelationalClientError
        from ..providers.mysql_family.mysql_binlog_archives import BinlogArchiveError
        from ..providers.mysql_family.mysql_clone import CloneError
        try: return action(self, server, operation, request)
        except (BinlogArchiveError, CloneError, ProviderToolError, RelationalClientError) as error: raise ProviderWorkspaceError(str(error)) from None
        except OSError: raise ProviderWorkspaceError('Native instance restore storage is unavailable') from None

    def mysql_instance_acceptance(self, server, operation, request):
        from .mysql_instance_acceptance_service import action
        from ..sdk.tooling import ProviderToolError
        from ..sdk.relational import RelationalClientError
        from ..providers.mysql_family.mysql_binlog_archives import BinlogArchiveError
        from ..providers.mysql_family.mysql_clone import CloneError
        try: return action(self, server, operation, request)
        except (BinlogArchiveError, CloneError, ProviderToolError, RelationalClientError) as error: raise ProviderWorkspaceError(str(error)) from None
        except OSError: raise ProviderWorkspaceError('Native instance acceptance storage is unavailable') from None

    def mysql_sandbox(self, server, operation, request):
        from .mysql_sandbox_service import action
        from ..sdk.tooling import ProviderToolError
        from ..providers.mysql_family.mysql_binlog_archives import BinlogArchiveError
        try: return action(self, server, operation, request)
        except (BinlogArchiveError, ProviderToolError) as error: raise ProviderWorkspaceError(str(error)) from None
        except (OSError, ValueError): raise ProviderWorkspaceError('Native sandbox host state or storage is unavailable') from None

    def mysql_topology(self, server, operation, request):
        from .mysql_topology_service import action
        from ..sdk.tooling import ProviderToolError
        from ..sdk.relational import RelationalClientError
        from ..providers.mysql_family.mysql_binlog_archives import BinlogArchiveError
        try: return action(self, server, operation, request)
        except (BinlogArchiveError, ProviderToolError, RelationalClientError) as error: raise ProviderWorkspaceError(str(error)) from None
        except OSError: raise ProviderWorkspaceError('Native topology receipt storage is unavailable') from None

    def mysql_binlog(self,server,operation,request):
        from .mysql_binlog_service import action
        from ..sdk.tooling import ProviderToolError
        from ..providers.mysql_family.mysql_binlog_archives import BinlogArchiveError
        from ..providers.mysql_family.mysql_binlog_integrity import BinlogIntegrityError
        try:return action(self,server,operation,request)
        except (BinlogArchiveError,BinlogIntegrityError,ProviderToolError) as error:raise ProviderWorkspaceError(str(error)) from None
        except OSError:raise ProviderWorkspaceError('Native archive storage is unavailable') from None

    def mysql_raw_binlog(self,server,operation,request):
        from .mysql_raw_binlog_service import action
        from ..sdk.tooling import ProviderToolError
        from ..sdk.relational import RelationalClientError
        from ..providers.mysql_family.mysql_binlog_archives import BinlogArchiveError
        from ..providers.mysql_family.mysql_binlog_integrity import BinlogIntegrityError
        from ..providers.mysql_family.mysql_clone import CloneError
        try:return action(self,server,operation,request)
        except (BinlogArchiveError,BinlogIntegrityError,CloneError,ProviderToolError) as error:raise ProviderWorkspaceError(str(error)) from None
        except RelationalClientError:raise ProviderWorkspaceError('Native raw archive client or credential binding is unavailable') from None
        except OSError:raise ProviderWorkspaceError('Native raw archive storage is unavailable') from None

    def continuous_binlog(self,server,operation,request,family):
        from .continuous_binlog_service import action
        from ..sdk.tooling import ProviderToolError
        from ..sdk.relational import RelationalClientError
        from ..providers.mysql_family.mysql_binlog_archives import BinlogArchiveError
        from ..providers.mysql_family.mysql_binlog_integrity import BinlogIntegrityError
        from ..providers.mysql_family.mysql_clone import CloneError
        try:return action(self,server,operation,request,family)
        except (BinlogArchiveError,BinlogIntegrityError,CloneError,ProviderToolError) as error:raise ProviderWorkspaceError(str(error)) from None
        except RelationalClientError:raise ProviderWorkspaceError('Native receiver client or credential binding is unavailable') from None
        except OSError:raise ProviderWorkspaceError('Native receiver storage is unavailable') from None

    def sqlite_capture_export(self,server,operation,request):
        from .sqlite_capture_service import action
        from ..data_studio.models import DataStudioError
        from ..sdk import RelationalClientError
        try:return action(self,server,operation,request)
        except (ValueError,OSError,DataStudioError,RelationalClientError) as error:raise ProviderWorkspaceError(str(error)) from None

    def sqlite_changeset(self,server,operation,request):
        import sqlite3
        from .sqlite_changeset_service import action
        from ..data_studio.models import DataStudioError
        from ..sdk import RelationalClientError
        try:return action(self,server,operation,request)
        except (ValueError,OSError,DataStudioError,RelationalClientError) as error:raise ProviderWorkspaceError(str(error)) from None
        except sqlite3.Error:raise ProviderWorkspaceError('Native SQLite connection or metadata could not be inspected') from None

    def mysql_binlog_replay(self,server,operation,request):
        from .mysql_binlog_replay_service import action
        from ..sdk.tooling import ProviderToolError
        from ..sdk.relational import RelationalClientError
        from ..providers.mysql_family.mysql_binlog_archives import BinlogArchiveError
        from ..providers.mysql_family.mysql_binlog_integrity import BinlogIntegrityError
        from ..providers.mysql_family.mysql_clone import CloneError
        try:return action(self,server,operation,request)
        except (BinlogArchiveError,BinlogIntegrityError,CloneError,ProviderToolError) as error:raise ProviderWorkspaceError(str(error)) from None
        except RelationalClientError:raise ProviderWorkspaceError('Native replay client or credential binding is unavailable') from None
        except OSError:raise ProviderWorkspaceError('Native replay storage is unavailable') from None

    def mariadb_binlog_replay(self,server,operation,request):
        from .mariadb_binlog_replay_service import action
        from ..sdk.tooling import ProviderToolError
        from ..sdk.relational import RelationalClientError
        from ..providers.mysql_family.mysql_binlog_archives import BinlogArchiveError
        from ..providers.mysql_family.mysql_binlog_integrity import BinlogIntegrityError
        from ..providers.mysql_family.mysql_clone import CloneError
        try:return action(self,server,operation,request)
        except (BinlogArchiveError,BinlogIntegrityError,CloneError,ProviderToolError) as error:raise ProviderWorkspaceError(str(error)) from None
        except RelationalClientError:raise ProviderWorkspaceError('Native replay client or credential binding is unavailable') from None
        except OSError:raise ProviderWorkspaceError('Native replay storage is unavailable') from None

    def mariadb_binlog(self,server,operation,request):
        from .mariadb_binlog_service import action
        from ..sdk.tooling import ProviderToolError
        from ..providers.mysql_family.mysql_binlog_archives import BinlogArchiveError
        from ..providers.mysql_family.mysql_binlog_integrity import BinlogIntegrityError
        try:return action(self,server,operation,request)
        except (BinlogArchiveError,BinlogIntegrityError,ProviderToolError) as error:raise ProviderWorkspaceError(str(error)) from None
        except OSError:raise ProviderWorkspaceError('Native archive storage is unavailable') from None

    def mariadb_physical(self, server, operation, request):
        from .mariadb_physical_service import action
        from ..providers.mysql_family.mariadb_physical import MariaDBPhysicalError
        from ..providers.mysql_family.mysql_binlog_archives import BinlogArchiveError
        from ..sdk.relational import RelationalClientError
        from mariadb import Error as NativeError
        try:
            return action(self, server, operation, request)
        except (MariaDBPhysicalError, BinlogArchiveError, RelationalClientError) as error:
            raise ProviderWorkspaceError(str(error)) from None
        except NativeError as error:
            raise ProviderWorkspaceError(
                f'Native MariaDB physical source/recovery SQL failed ({error.errno}, {error.sqlstate})'
            ) from None
        except OSError as error:
            raise ProviderWorkspaceError(f'MariaDB physical storage/host error: {error}') from None

    def mariadb_host(self, server, operation, request):
        from .mariadb_host_service import action
        from ..providers.mysql_family.mariadb_host_services import MariaDBHostError
        from ..sdk.relational import RelationalClientError
        from mariadb import Error as NativeError
        try:
            return action(self, server, operation, request)
        except (MariaDBHostError, RelationalClientError) as error:
            raise ProviderWorkspaceError(str(error)) from None
        except NativeError as error:
            raise ProviderWorkspaceError(
                f'Native MariaDB host readiness probe failed ({error.errno}, {error.sqlstate})'
            ) from None
        except OSError as error:
            raise ProviderWorkspaceError(f'MariaDB host file/service error: {error}') from None

    def mariadb_upgrade(self, server, operation, request):
        from .mariadb_upgrade_service import action
        from ..providers.mysql_family.mariadb_host_upgrade import MariaDBUpgradeError
        from ..sdk.relational import RelationalClientError
        from mariadb import Error as NativeError
        try:
            return action(self, server, operation, request)
        except (MariaDBUpgradeError, RelationalClientError) as error:
            raise ProviderWorkspaceError(str(error)) from None
        except NativeError as error:
            raise ProviderWorkspaceError(
                f'Native MariaDB upgrade SQL inspection failed ({error.errno}, {error.sqlstate})'
            ) from None
        except OSError as error:
            raise ProviderWorkspaceError(f'MariaDB upgrade storage/host error: {error}') from None

    def mariadb_galera(self, server, operation, request):
        from .mariadb_galera_service import action
        from ..providers.mysql_family.mariadb_galera import MariaDBGaleraError
        from ..providers.mysql_family.mysql_binlog_archives import BinlogArchiveError
        from ..sdk.relational import RelationalClientError
        from mariadb import Error as NativeError
        try:
            return action(self, server, operation, request)
        except (MariaDBGaleraError, BinlogArchiveError, RelationalClientError) as error:
            raise ProviderWorkspaceError(str(error)) from None
        except NativeError as error:
            raise ProviderWorkspaceError(
                f'Native MariaDB Galera SQL failed ({error.errno}, {error.sqlstate})'
            ) from None
        except OSError as error:
            raise ProviderWorkspaceError(f'MariaDB Galera storage/host error: {error}') from None

    def postgresql_large_object_file(self,server,operation,request):
        from .postgresql_large_object_service import action
        from ..providers.postgresql.large_object_files import LargeObjectFileError
        try:return action(self,server,operation,request)
        except LargeObjectFileError as error:raise ProviderWorkspaceError(str(error)) from None

    def postgresql_server_catalog(self, server, request):
        from ..providers.postgresql.provider import PostgreSQLProvider
        from ..providers.postgresql.server_catalog import inventory, bundle, export_inventory
        if not isinstance(request, dict) or set(request) - {'database_ids', 'include_system'}:
            raise ProviderWorkspaceError('Invalid PostgreSQL server catalog request')
        if type(request.get('include_system', False)) is not bool:
            raise ProviderWorkspaceError('PostgreSQL system-object inclusion must be boolean')
        context, endpoint, _root = self.endpoint_service.workspace(server, database_target_id=None)
        provider = self.endpoint_service.provider_registry.resolve(context).instance
        if not isinstance(provider, PostgreSQLProvider):
            raise ProviderWorkspaceError('Select a native PostgreSQL server')
        try:
            if 'database_ids' not in request:
                result = inventory(provider, endpoint['route'])
                result['document'] = export_inventory(result, context.endpoint_id, endpoint['route']['server_id'],
                    include_system=request.get('include_system', False))
                return result
            return bundle(provider, endpoint['route'], context.endpoint_id, request['database_ids'],
                          include_system=request.get('include_system', False))
        except ValueError as error:
            raise ProviderWorkspaceError(str(error)) from None

    def postgresql_schema_application(self, server, action, request):
        from dataclasses import asdict
        from .postgresql_schema_apply import PostgreSQLSchemaApplications
        from .firebird_schema_plan import digest
        from .firebird_catalog_import import read_catalog
        from ..operations.store import JsonOperationStore
        from ..providers.postgresql.provider import PostgreSQLProvider
        from ..providers.postgresql.schema_application import apply_review
        from ..providers.postgresql.connection_target import database_oid
        if not isinstance(request, dict) or database_oid(request.get('database_target_id')) is None:
            raise ProviderWorkspaceError('Select an explicit PostgreSQL database target')
        target = request['database_target_id']
        context, endpoint, _root = self.endpoint_service.workspace(server, database_target_id=target)
        provider = self.endpoint_service.provider_registry.resolve(context).instance
        if not isinstance(provider, PostgreSQLProvider):
            raise ProviderWorkspaceError('Native schema application requires PostgreSQL')
        provider.permissions.require('administer', 'resource')
        store = getattr(self.operation_bus, 'store', None)
        if not isinstance(store, JsonOperationStore):
            raise ProviderWorkspaceError('Native application requires durable operation storage')
        applications = PostgreSQLSchemaApplications(str(store.path) + '.postgresql-schema-applications.json')
        owner = self._principal_id(server)
        binding = digest({'context': asdict(context), 'route': endpoint['route'], 'target': target})
        try:
            if action == 'postgresql_schema_review':
                if set(request) != {'baseline', 'source', 'execution_sha256', 'database_target_id', 'include_system'}:
                    raise ValueError('Invalid PostgreSQL schema review request')
                plan = self.postgresql_catalog(server, {key: value for key, value in request.items()
                    if key != 'execution_sha256'}, plan=True)
                if plan['execution_sha256'] != request['execution_sha256']:
                    raise ValueError('The displayed plan changed; preview native changes again')
                return applications.review(plan, read_catalog(request['baseline'], engine='postgresql'),
                    read_catalog(request['source'], engine='postgresql'), owner, binding, target)
            if action == 'postgresql_schema_receipt':
                if set(request) != {'review_id', 'database_target_id'} or not isinstance(request['review_id'], str):
                    raise ValueError('Invalid PostgreSQL schema receipt request')
                return applications.get(request['review_id'], owner, binding)
            if action != 'postgresql_schema_apply':
                raise ValueError('Unknown PostgreSQL schema application action')
            def execute(record):
                result = apply_review(provider, endpoint['route'], record)
                try:
                    self.resource_service.invalidate(context)
                    result['explorer_invalidated'] = True
                except Exception as error:
                    result['explorer_invalidated'] = False
                    result['refresh_error_type'] = type(error).__name__
                return result
            return applications.apply({key: value for key, value in request.items()
                if key != 'database_target_id'}, owner, binding, execute)
        except (ValueError, RecursionError) as error:
            raise ProviderWorkspaceError(str(error)) from None

    def postgresql_relational_review(self, server, request):
        from .firebird_relational_review import handoff
        if not isinstance(request, dict) or not {'original', 'snapshot'} <= request.keys():
            raise ProviderWorkspaceError('Original and edited relational designs are required')
        options = dict(request)
        original, snapshot = options.pop('original'), options.pop('snapshot')
        catalog = self.postgresql_catalog(server, options)
        try:
            return handoff(catalog['snapshot'], original, snapshot, engine='postgresql')
        except (ValueError, TypeError, KeyError) as error:
            raise ProviderWorkspaceError(str(error)) from None

    def _embedded_relational_review(self, engine, catalog, server, request):
        from .firebird_relational_review import handoff
        if not isinstance(request, dict) or not {'original', 'snapshot'} <= request.keys():
            raise ProviderWorkspaceError('Original and edited relational designs are required')
        options = dict(request)
        original, snapshot = options.pop('original'), options.pop('snapshot')
        allow_rebuilds = options.pop('allow_rebuilds', False)
        if type(allow_rebuilds) is not bool:
            raise ProviderWorkspaceError('Rebuild-backed constraint additions are a yes or no choice')
        catalog = catalog(server, options)
        try:
            return handoff(catalog['snapshot'], original, snapshot, engine=engine, allow_rebuilds=allow_rebuilds)
        except (ValueError, TypeError, KeyError) as error:
            raise ProviderWorkspaceError(str(error)) from None

    def sqlite_relational_review(self, server, request):
        return self._embedded_relational_review('sqlite', self.sqlite_catalog, server, request)

    def duckdb_relational_review(self, server, request):
        return self._embedded_relational_review('duckdb', self.duckdb_catalog, server, request)

    def duckdb_catalog(self, server, request, *, compare=False):
        from .duckdb_catalog_service import catalog
        try:
            return catalog(self, server, request, compare=compare)
        except ValueError as error:
            raise ProviderWorkspaceError(str(error)) from None

    def sqlite_catalog(self, server, request, *, compare=False):
        from .sqlite_catalog_service import catalog
        try:
            return catalog(self, server, request, compare=compare)
        except ValueError as error:
            raise ProviderWorkspaceError(str(error)) from None

    def sqlite_recovery(self, server, operation, request):
        from .sqlite_recovery_service import action
        try:
            return action(self, server, operation, request)
        except (ValueError, TypeError, KeyError, OSError) as error:
            raise ProviderWorkspaceError(str(error)) from None

    def sqlite_operations(self, server, operation, request, *, host_authorized=True):
        from .sqlite_operations_hub import dispatch_sqlite_operation
        try:
            return dispatch_sqlite_operation(self, server, operation, request, host_authorized=host_authorized)
        except (ValueError, TypeError, KeyError, OSError) as error:
            raise ProviderWorkspaceError(str(error)) from None

    def duckdb_operations(self, server, operation, request, *, host_authorized=True):
        from .duckdb_operations_hub import handle_operation
        try:
            return handle_operation(self, server, operation, request, host_authorized=host_authorized)
        except (ValueError, TypeError, KeyError, OSError) as error:
            raise ProviderWorkspaceError(str(error)) from None

    def sqlite_data_capture(self, server, request):
        from .sqlite_catalog_service import data
        try:
            return data(self, server, request)
        except ValueError as error:
            raise ProviderWorkspaceError(str(error)) from None

    def sqlite_data_script(self, server, request):
        from .sqlite_catalog_service import data_script
        try:
            return data_script(self, server, request)
        except (ValueError, TypeError, KeyError) as error:
            raise ProviderWorkspaceError(str(error)) from None

    def sqlite_test_data(self, server, request):
        from .sqlite_catalog_service import test_data
        try:
            return test_data(self, server, request)
        except (ValueError, TypeError, KeyError) as error:
            raise ProviderWorkspaceError(str(error)) from None

    def sqlite_schema_plan(self, server, request):
        from .sqlite_catalog_service import schema_plan
        try:
            return schema_plan(self, server, request)
        except (ValueError, TypeError, KeyError) as error:
            raise ProviderWorkspaceError(str(error)) from None

    def sqlite_fts_configuration_design(self, server, request):
        from .sqlite_catalog_service import fts_configuration_design
        try:
            return fts_configuration_design(self, server, request)
        except (ValueError, TypeError, KeyError) as error:
            raise ProviderWorkspaceError(str(error)) from None

    def sqlite_schema_object_design(self,server,request):
        from .sqlite_catalog_service import object_design
        try:return object_design(self,server,request)
        except (ValueError,TypeError,KeyError) as error:raise ProviderWorkspaceError(str(error)) from None

    def sqlite_schema_column_design(self,server,request):
        from .sqlite_catalog_service import column_design
        try:return column_design(self,server,request)
        except (ValueError,TypeError,KeyError) as error:raise ProviderWorkspaceError(str(error)) from None

    def sqlite_schema_rename_design(self, server, request):
        from .sqlite_catalog_service import schema_plan
        try:
            return schema_plan(self,server,request,generate_renames=True)
        except (ValueError,TypeError,KeyError) as error:
            raise ProviderWorkspaceError(str(error)) from None

    def sqlite_schema_application(self, server, action, request):
        from dataclasses import asdict
        import os
        import stat
        from .sqlite_schema_apply import SQLiteSchemaApplications, apply_review
        from .firebird_catalog_import import read_catalog
        from .firebird_schema_plan import digest
        from ..operations.store import JsonOperationStore
        from ..providers.sqlite.provider import SQLiteProvider
        from ..providers.embedded_route import contained_database
        if (not isinstance(request, dict) or
                not isinstance(request.get('database_target_id'), str) or
                not request['database_target_id']):
            raise ProviderWorkspaceError('Select an exact SQLite registered file')
        target = request['database_target_id']
        context, endpoint, _root = self.endpoint_service.workspace(
            server, database_target_id=target)
        provider = self.endpoint_service.provider_registry.resolve(context).instance
        if not isinstance(provider, SQLiteProvider) or context.profile_id != 'sqlite-native':
            raise ProviderWorkspaceError('Native schema application requires SQLite')
        provider._require('administer', 'resource')
        store = getattr(self.operation_bus, 'store', None)
        if not isinstance(store, JsonOperationStore):
            raise ProviderWorkspaceError('Native application requires durable receipt storage')
        try:
            path = contained_database(endpoint['route'])
            if path == ':memory:':
                raise ValueError('Native application requires an existing writable SQLite file')
            info = os.stat(path)
            if not stat.S_ISREG(info.st_mode) or endpoint['route'].get('read_only') is True:
                raise ValueError('Native application requires an existing writable SQLite file')
            applications = SQLiteSchemaApplications(
                str(store.path) + '.sqlite-schema-applications.json')
            owner = self._principal_id(server)
            binding = digest({'context': asdict(context), 'route': endpoint['route'],
                'target': target, 'file_identity': [info.st_dev, info.st_ino]})
            if action == 'sqlite_schema_review':
                if (not {'database_target_id', 'baseline', 'desired', 'execution_sha256'} <= set(request) or
                        set(request) - {'database_target_id', 'baseline', 'desired', 'execution_sha256', 'deletions', 'rebuilds', 'column_renames', 'renames', 'fts_rebindings'}):
                    raise ValueError('Invalid SQLite schema review request')
                preview = self.sqlite_schema_plan(server, {key: value for key, value in request.items()
                    if key != 'execution_sha256'})
                if preview['execution_sha256'] != request['execution_sha256']:
                    raise ValueError('Displayed SQLite plan changed; preview again')
                return applications.review(preview,
                    read_catalog(request['baseline'], engine='sqlite'),
                    read_catalog(request['desired'], engine='sqlite'),
                    owner, binding, target,
                    file_identity=[info.st_dev, info.st_ino])
            if action == 'sqlite_schema_receipt':
                if set(request) != {'database_target_id', 'review_id'} or not isinstance(request['review_id'], str):
                    raise ValueError('Invalid SQLite schema receipt request')
                return applications.get(request['review_id'], owner, binding)
            if action != 'sqlite_schema_apply' or set(request) != {
                    'database_target_id', 'review_id', 'review_digest', 'confirmed'}:
                raise ValueError('Invalid SQLite schema application request')
            def execute(record):
                outcome = apply_review(provider, endpoint['route'], record)
                if outcome['state'] != 'not_dispatched':
                    try:
                        self.resource_service.invalidate(context)
                        outcome['explorer_invalidated'] = True
                    except Exception as error:
                        outcome.update(explorer_invalidated=False,
                                       refresh_error_type=type(error).__name__)
                return outcome
            return applications.apply({key: value for key, value in request.items()
                if key != 'database_target_id'}, owner, binding, execute)
        except (OSError, ValueError, TypeError, KeyError) as error:
            raise ProviderWorkspaceError(str(error)) from None

    def duckdb_data_capture(self, server, request):
        from .duckdb_catalog_service import data
        try:
            return data(self, server, request)
        except ValueError as error:
            raise ProviderWorkspaceError(str(error)) from None

    def duckdb_test_data(self, server, request):
        from .duckdb_catalog_service import test_data
        try:
            return test_data(self, server, request)
        except (ValueError, TypeError, KeyError) as error:
            raise ProviderWorkspaceError(str(error)) from None

    def duckdb_copy_plan(self, server, request):
        from .duckdb_catalog_service import copy_plan
        try:
            return copy_plan(self, server, request)
        except (ValueError, TypeError, KeyError) as error:
            raise ProviderWorkspaceError(str(error)) from None

    def duckdb_attachment_plan(self, server, request):
        from .duckdb_attachment import plan
        from ..providers.duckdb.provider import DuckDBPilotProvider
        if not isinstance(request, dict) or not isinstance(request.get('database_target_id'), str) or not request['database_target_id']:
            raise ProviderWorkspaceError('Select a registered DuckDB database file')
        target = request['database_target_id']
        context, endpoint, _root = self.endpoint_service.workspace(server, database_target_id=target)
        provider = self.endpoint_service.provider_registry.resolve(context).instance
        if not isinstance(provider, DuckDBPilotProvider) or context.profile_id != 'duckdb-native':
            raise ProviderWorkspaceError('Select a native DuckDB endpoint')
        provider._require('execute', 'resource')
        try:
            return plan(endpoint['route'], {key: value for key, value in request.items()
                if key != 'database_target_id'})
        except (ValueError, TypeError, KeyError) as error:
            raise ProviderWorkspaceError(str(error)) from None

    def duckdb_design_asset(self, server, action, request):
        from .assets import ProjectAssetError
        from .firebird_design_assets import NativeDesignAssets
        from sqlalchemy.exc import IntegrityError
        from sqlalchemy.orm.exc import StaleDataError
        if not isinstance(request, dict) or not isinstance(request.get('database_target_id'), str) or not request['database_target_id']:
            raise ProviderWorkspaceError('Select a registered DuckDB database file')
        context, _endpoint, _root = self.endpoint_service.workspace(
            server, database_target_id=request['database_target_id'])
        if context.profile_id != 'duckdb-native' or context.provider_id != 'org.cdeadmin.duckdb':
            raise ProviderWorkspaceError('Select a native DuckDB endpoint')
        assets = self.firebird_design_assets.assets
        try:
            return NativeDesignAssets(assets, engine='duckdb').apply(self._principal_id(server), {
                'endpoint_id': str(context.endpoint_id),
                'database_target_id': request['database_target_id']}, action, request)
        except ProjectAssetError as error:
            raise ProviderWorkspaceError(str(error)) from None
        except (IntegrityError, StaleDataError):
            assets.repository.rollback()
            raise ProviderWorkspaceError('Design storage changed concurrently; reload before saving') from None

    def sqlite_design_asset(self, server, action, request):
        from .assets import ProjectAssetError
        from .firebird_design_assets import NativeDesignAssets
        from sqlalchemy.exc import IntegrityError
        from sqlalchemy.orm.exc import StaleDataError
        if (not isinstance(request, dict) or
                not isinstance(request.get('database_target_id'), str) or
                not request['database_target_id']):
            raise ProviderWorkspaceError('Select a registered SQLite database file')
        context, _endpoint, _root = self.endpoint_service.workspace(
            server, database_target_id=request['database_target_id'])
        if (context.profile_id != 'sqlite-native' or
                context.provider_id != 'org.cdeadmin.sqlite'):
            raise ProviderWorkspaceError('Select a native SQLite endpoint')
        assets = self.firebird_design_assets.assets
        try:
            return NativeDesignAssets(assets, engine='sqlite').apply(
                self._principal_id(server), {
                    'endpoint_id': str(context.endpoint_id),
                    'database_target_id': request['database_target_id']},
                action, request)
        except ProjectAssetError as error:
            raise ProviderWorkspaceError(str(error)) from None
        except (IntegrityError, StaleDataError):
            assets.repository.rollback()
            raise ProviderWorkspaceError(
                'Design storage changed concurrently; reload before saving') from None

    @staticmethod
    def _apply_duckdb_preservation_overrides(desired, overrides):
        if overrides is None:
            return desired
        if not isinstance(overrides, dict) or len(overrides) > 32:
            raise ValueError('preservation_overrides must map at most 32 resource IDs to change specs')
        for rid, spec in overrides.items():
            if not isinstance(rid, str) or not rid or not isinstance(spec, dict):
                raise ValueError('Each preservation_overrides entry requires a resource_id and dict spec')
            row = desired['rows'].get(rid)
            if row is None:
                raise ValueError(f'Preservation override target {rid!r} is absent from desired SBN')
            row['native'] = {**row.get('native', {}), 'duckdb_change': copy.deepcopy(spec)}
        return desired

    def duckdb_schema_plan(self, server, request):
        from .firebird_catalog_import import read_catalog
        from .firebird_catalog_export import build_export
        from .duckdb_schema_plan import plan
        from ..providers.duckdb.provider import DuckDBPilotProvider
        if (not isinstance(request, dict) or
                not {'database_target_id', 'baseline', 'desired'} <= set(request) or
                set(request) - {'database_target_id', 'baseline', 'desired', 'preservation_overrides'}):
            raise ProviderWorkspaceError('DuckDB schema preview requires exact baseline and desired SBN')
        target = request['database_target_id']
        if not isinstance(target, str) or not target:
            raise ProviderWorkspaceError('Select a registered DuckDB database file')
        try:
            baseline = read_catalog(request['baseline'], engine='duckdb')
            desired = self._apply_duckdb_preservation_overrides(
                read_catalog(request['desired'], engine='duckdb'),
                request.get('preservation_overrides'),
            )
            context, endpoint, _root = self.endpoint_service.workspace(server, database_target_id=target)
            provider = self.endpoint_service.provider_registry.resolve(context).instance
            if not isinstance(provider, DuckDBPilotProvider) or context.profile_id != 'duckdb-native':
                raise ValueError('Select a native DuckDB endpoint')
            if any(model['provenance']['endpoint_id'] != str(context.endpoint_id) or
                   model['provenance']['database_target_id'] != target for model in (baseline, desired)):
                raise ValueError('Design belongs to another endpoint or registered DuckDB file')
            captured = provider.capture_catalog(endpoint['route'], include_system=False)
            live = build_export(captured['resources'], endpoint_id=str(context.endpoint_id),
                target_id=target, generation=captured['generation'], include_system=False,
                refreshed=True, engine='duckdb', native_model=True)
            return plan(baseline, desired, live)
        except ValueError as error:
            raise ProviderWorkspaceError(str(error)) from None

    def duckdb_schema_application(self, server, action, request):
        from dataclasses import asdict
        import os
        import stat
        from .duckdb_schema_apply import DuckDBSchemaApplications
        from .firebird_catalog_import import read_catalog
        from .firebird_schema_plan import digest
        from ..operations.store import JsonOperationStore
        from ..providers.duckdb.provider import DuckDBPilotProvider
        from ..providers.duckdb.schema_application import apply_review
        from ..providers.embedded_route import contained_database
        if not isinstance(request, dict) or not isinstance(request.get('database_target_id'), str) or not request['database_target_id']:
            raise ProviderWorkspaceError('Select an exact DuckDB registered file')
        target = request['database_target_id']
        context, endpoint, _root = self.endpoint_service.workspace(server, database_target_id=target)
        provider = self.endpoint_service.provider_registry.resolve(context).instance
        if not isinstance(provider, DuckDBPilotProvider) or context.profile_id != 'duckdb-native':
            raise ProviderWorkspaceError('Native application requires DuckDB')
        provider._require('administer', 'resource')
        store = getattr(self.operation_bus, 'store', None)
        if not isinstance(store, JsonOperationStore):
            raise ProviderWorkspaceError('Native application requires durable receipt storage')
        try:
            path = contained_database(endpoint['route'])
            if path == ':memory:':
                raise ValueError('Native application requires an existing writable registered file')
            info = os.stat(path)
            if not stat.S_ISREG(info.st_mode) or endpoint['route'].get('read_only') is True:
                raise ValueError('Native application requires an existing writable registered file')
            applications = DuckDBSchemaApplications(str(store.path) + '.duckdb-schema-applications.json')
            owner = self._principal_id(server)
            binding = digest({'context': asdict(context), 'route': endpoint['route'],
                'target': target, 'file_identity': [info.st_dev, info.st_ino]})
            if action == 'duckdb_schema_review':
                if (not {'database_target_id', 'baseline', 'desired', 'execution_sha256'} <= set(request) or
                        set(request) - {'database_target_id', 'baseline', 'desired', 'execution_sha256', 'preservation_overrides'}):
                    raise ValueError('Invalid native schema review request')
                preview = self.duckdb_schema_plan(server, {key: value for key, value in request.items()
                    if key != 'execution_sha256'})
                if preview['execution_sha256'] != request['execution_sha256']:
                    raise ValueError('Displayed plan changed; preview native changes again')
                desired_model = self._apply_duckdb_preservation_overrides(
                    read_catalog(request['desired'], engine='duckdb'),
                    request.get('preservation_overrides'),
                )
                return applications.review(preview, read_catalog(request['baseline'], engine='duckdb'),
                    desired_model, owner, binding, target,
                    file_identity=[info.st_dev, info.st_ino])
            if action == 'duckdb_schema_receipt':
                if set(request) != {'database_target_id', 'review_id'} or not isinstance(request['review_id'], str):
                    raise ValueError('Invalid native schema receipt request')
                return applications.get(request['review_id'], owner, binding)
            if action != 'duckdb_schema_apply' or set(request) != {
                    'database_target_id', 'review_id', 'review_digest', 'confirmed'}:
                raise ValueError('Invalid native schema application request')
            def execute(record):
                outcome = apply_review(provider, endpoint['route'], record)
                if outcome['state'] != 'not_dispatched':
                    try:
                        self.resource_service.invalidate(context)
                        outcome['explorer_invalidated'] = True
                    except Exception as error:
                        outcome.update(explorer_invalidated=False, refresh_error_type=type(error).__name__)
                return outcome
            return applications.apply({key: value for key, value in request.items()
                if key != 'database_target_id'}, owner, binding, execute)
        except (OSError, ValueError, TypeError, KeyError) as error:
            raise ProviderWorkspaceError(str(error)) from None

    def export_firebird_catalog(self, server, request, *, _native_model=False):
        """Capture one admitted catalog generation into documentary SBN."""
        from .firebird_catalog_export import build_export, MAX_RESOURCES
        if (not isinstance(request, dict) or set(request) - {
                'generation', 'database_target_id', 'resource_id',
                'include_system', 'refresh'}):
            raise ProviderWorkspaceError('Invalid Firebird catalog export request')
        if getattr(getattr(server, 'endpoint_profile', None), 'profile_id', None) not in {
                'firebird-native', 'firebird-embedded'}:
            raise ProviderWorkspaceError('Select a native Firebird endpoint')
        generation = request.get('generation')
        if not isinstance(generation, str) or not generation:
            raise ProviderWorkspaceError('Catalog generation is required')
        for name in ('include_system', 'refresh'):
            if name in request and type(request[name]) is not bool:
                raise ProviderWorkspaceError('Invalid catalog export option')
        resource_id = request.get('resource_id')
        if resource_id is not None and (not isinstance(resource_id, str) or not resource_id):
            raise ProviderWorkspaceError('Invalid catalog export resource')
        target = request.get('database_target_id', Ellipsis)
        context, endpoint, root = self.endpoint_service.workspace(server, database_target_id=target)
        if not endpoint['route'].get('database'):
            raise ProviderWorkspaceError('Select a registered Firebird database')
        resolved_target = target
        if target is Ellipsis:
            # Bind provenance to the route actually captured above, not whichever
            # target may have become active by the time export completes.
            targets = self.endpoint_service.database_catalog(server)['targets']
            matches = [item['target_id'] for item in targets
                       if item['database'] == endpoint['route']['database']]
            if len(matches) != 1:
                raise ProviderWorkspaceError('Select an unambiguous registered database target')
            resolved_target = matches[0]
        first = self.resource_service.list_page(
            context, root, page_size=500, expected_generation=generation,
            provider_route=endpoint['route']).to_dict()
        # Reject stale/foreign selections before an explicit invalidation.
        if resource_id is not None:
            self.resource_service.inspect(context, ResourceRef(context.endpoint_id, resource_id),
                expected_generation=generation, provider_route=endpoint['route'])
        if request.get('refresh', False):
            self.resource_service.invalidate(context)
            first = self.resource_service.list_page(
                context, root, page_size=500, provider_route=endpoint['route']).to_dict()
        generation = first['generation']
        resources = list(first['items'])
        continuation = first.get('next_cursor')
        while continuation is not None:
            if len(resources) >= MAX_RESOURCES:
                raise ProviderWorkspaceError('Catalog exceeds the export resource limit')
            page = self.resource_service.list_page(
                context, root, page_size=500, cursor=continuation,
                expected_generation=generation, provider_route=endpoint['route']).to_dict()
            resources.extend(page['items'])
            continuation = page.get('next_cursor')
        try:
            return build_export(resources, endpoint_id=context.endpoint_id,
                target_id=resolved_target,
                generation=generation, resource_id=resource_id,
                include_system=request.get('include_system', False),
                refreshed=request.get('refresh', False), native_model=_native_model)
        except (ValueError, TypeError) as error:
            raise ProviderWorkspaceError(str(error)) from None

    def capture_firebird_registered_catalog(self, server, request):
        """Capture an explicitly selected registration without activating it."""
        if (not isinstance(request, dict) or set(request) - {
                'target_id', 'include_system', 'refresh'} or
                not isinstance(request.get('target_id'), str) or
                not request['target_id'] or len(request['target_id']) > 1024):
            raise ProviderWorkspaceError('Select a registered Firebird database')
        if getattr(getattr(server, 'endpoint_profile', None), 'profile_id', None) not in {
                'firebird-native', 'firebird-embedded'}:
            raise ProviderWorkspaceError('Select a native Firebird endpoint')
        for key in ('include_system', 'refresh'):
            if key in request and type(request[key]) is not bool:
                raise ProviderWorkspaceError('Invalid catalog capture option')
        target = request['target_id']
        if not any(item['target_id'] == target for item in
                   self.endpoint_service.database_catalog(server)['targets']):
            raise ProviderWorkspaceError('Database registration is unavailable')
        snapshot = self.navigator_snapshot(server, database_target_id=target)
        result = self.export_firebird_catalog(server, {
            'generation': snapshot['generation'], 'database_target_id': target,
            'include_system': request.get('include_system', False),
            'refresh': request.get('refresh', False)})
        return {'target_id': target, **result}

    def firebird_design_asset(self, server, action, request):
        from .assets import ProjectAssetError
        from sqlalchemy.exc import IntegrityError
        from sqlalchemy.orm.exc import StaleDataError
        if (not isinstance(request, dict) or
                getattr(getattr(server, 'endpoint_profile', None), 'profile_id', None)
                not in {'firebird-native', 'firebird-embedded'}):
            raise ProviderWorkspaceError('Select a registered Firebird design scope')
        target = request.get('database_target_id')
        if not isinstance(target, str) or not target or not any(
                item['target_id'] == target for item in
                self.endpoint_service.database_catalog(server)['targets']):
            raise ProviderWorkspaceError('Design database registration is unavailable')
        context, _endpoint, _root = self.endpoint_service.workspace(server, database_target_id=target)
        try:
            return self.firebird_design_assets.apply(self._principal_id(server), {
                'endpoint_id': str(context.endpoint_id), 'database_target_id': target}, action, request)
        except ProjectAssetError as error:
            raise ProviderWorkspaceError(str(error)) from None
        except (IntegrityError, StaleDataError):
            self.firebird_design_assets.assets.repository.rollback()
            raise ProviderWorkspaceError('Design storage changed concurrently; reload before saving') from None

    def firebird_relational_review(self, server, request):
        from .firebird_relational_review import handoff
        if not isinstance(request, dict) or not {'original', 'snapshot'} <= request.keys():
            raise ProviderWorkspaceError('Original and edited relational designs are required')
        options = dict(request)
        original, snapshot = options.pop('original'), options.pop('snapshot')
        options['refresh'] = True
        catalog = self.export_firebird_catalog(server, options)
        try:
            return handoff(catalog['snapshot'], original, snapshot)
        except (ValueError, TypeError, KeyError) as error:
            raise ProviderWorkspaceError(str(error)) from None

    def plan_firebird_data_import(self, server, request):
        from .firebird_data_import import preview
        if not isinstance(request, dict) or 'source' not in request:
            raise ProviderWorkspaceError('Data archive source is required')
        options = dict(request)
        source = options.pop('source')
        row_order = options.pop('row_order', None)
        model = self.export_firebird_catalog(server, options, _native_model=True)
        try:
            return preview(source, model, row_order=row_order)
        except (ValueError, TypeError, KeyError) as error:
            raise ProviderWorkspaceError(str(error)) from None

    def export_firebird_data(self, server, request):
        from .firebird_data_export import capture
        if not isinstance(request, dict):
            raise ProviderWorkspaceError('Invalid data export request')
        options = dict(request)
        contents = options.pop('contents', 'data')
        if options.get('include_system'):
            raise ProviderWorkspaceError('System rows are not portable user data')
        model = self.export_firebird_catalog(server, options, _native_model=True)
        try:
            return capture(self, server, model, contents=contents)
        except (ValueError, TypeError) as error:
            raise ProviderWorkspaceError(str(error)) from None

    def export_firebird_sql(self, server, request):
        from .firebird_sql_export import build_metadata
        model = self.export_firebird_catalog(server, request, _native_model=True)
        try:
            return build_metadata(model)
        except (ValueError, TypeError) as error:
            raise ProviderWorkspaceError(str(error)) from None

    def compare_firebird_catalog(self, server, request):
        """Compare an untrusted document with an authorized catalog capture."""
        from .firebird_catalog_import import read_catalog, compare_catalogs
        if not isinstance(request, dict) or 'source' not in request:
            raise ProviderWorkspaceError('Catalog document source is required')
        options = {key: value for key, value in request.items() if key != 'source'}
        # The existing exporter validates scope and authorizes access before the
        # document parser is admitted. Document provenance cannot select routes.
        current = self.export_firebird_catalog(server, options, _native_model=True)
        try:
            document = read_catalog(request['source'])
            return compare_catalogs(document, current)
        except (ValueError, RecursionError) as error:
            raise ProviderWorkspaceError(str(error)) from None

    def plan_firebird_schema(self, server, request):
        from .firebird_catalog_import import read_catalog
        from .firebird_schema_plan import build_plan
        if (not isinstance(request, dict) or set(request) - {
                'generation', 'database_target_id', 'baseline', 'desired', 'refresh'} or
                not {'baseline', 'desired'} <= request.keys()):
            raise ProviderWorkspaceError('Invalid Firebird schema planning request')
        options = {key: value for key, value in request.items() if key not in {'baseline', 'desired'}}
        options['include_system'] = True  # Index names share the database-wide namespace.
        # Current metadata and endpoint/version context always come from the
        # authorized provider, not imported document provenance.
        current = self.export_firebird_catalog(server, options, _native_model=True)
        try:
            return build_plan(read_catalog(request['baseline']), read_catalog(request['desired']), current)
        except (ValueError, RecursionError) as error:
            raise ProviderWorkspaceError(str(error)) from None

    def firebird_schema_application(self, server, action, request):
        from .firebird_schema_apply import SchemaApplications, SchemaApplyError
        from .firebird_schema_plan import digest
        from .firebird_catalog_import import read_catalog
        from ..operations.store import JsonOperationStore
        from ..providers.firebird.provider import FirebirdProvider
        from ..providers.firebird.schema_application import apply_review
        from dataclasses import asdict
        if not isinstance(request, dict):
            raise ProviderWorkspaceError('Schema application request must be an object')
        target = request.get('database_target_id')
        if not isinstance(target, str) or not target:
            raise ProviderWorkspaceError('Select an explicit registered database target')
        context, endpoint, _root = self.endpoint_service.workspace(server, database_target_id=target)
        provider = self.endpoint_service.provider_registry.resolve(context).instance
        if not isinstance(provider, FirebirdProvider):
            raise ProviderWorkspaceError('Native schema application requires Firebird')
        provider._admit_transport({'route': endpoint['route']})
        provider.permissions.require('administer', 'resource')
        store = getattr(self.operation_bus, 'store', None)
        if not isinstance(store, JsonOperationStore):
            raise ProviderWorkspaceError('Native schema application requires durable operation storage')
        applications = SchemaApplications(str(store.path) + '.schema-applications.json')
        owner = self._principal_id(server)
        binding = digest({'context': asdict(context), 'route': endpoint['route'], 'target': target})
        try:
            if action == 'firebird_schema_review':
                if set(request) - {'baseline', 'desired', 'generation', 'execution_sha256', 'database_target_id'} or not {
                        'baseline', 'desired', 'execution_sha256'} <= request.keys():
                    raise SchemaApplyError('Invalid schema review request')
                plan = self.plan_firebird_schema(server, {key: value for key, value in {
                    **request, 'refresh': True}.items() if key != 'execution_sha256'})
                if plan['execution_sha256'] != request['execution_sha256']:
                    raise SchemaApplyError('The displayed plan changed; preview native changes again')
                return applications.review(plan, read_catalog(request['baseline']), read_catalog(request['desired']),
                                           owner, binding, endpoint['route']['database'])
            if action == 'firebird_schema_receipt':
                if set(request) != {'review_id', 'database_target_id'} or not isinstance(request['review_id'], str):
                    raise SchemaApplyError('Invalid schema receipt request')
                return applications.get(request['review_id'], owner, binding)
            if action != 'firebird_schema_apply':
                raise SchemaApplyError('Unknown schema application action')
            def execute(record):
                result = apply_review(provider, endpoint['route'], record)
                try:
                    self.resource_service.invalidate(context)
                    result['explorer_invalidated'] = True
                except Exception as error:
                    result['explorer_invalidated'] = False
                    result['refresh_error_type'] = type(error).__name__
                return result
            return applications.apply({key: value for key, value in request.items()
                                       if key != 'database_target_id'}, owner, binding, execute)
        except (ValueError, RecursionError) as error:
            raise ProviderWorkspaceError(str(error)) from None

    def inspect_resource(self, server, request):
        """Inspect one cached resource without trusting browser identity."""
        if not isinstance(request, dict) or set(request).difference({
                'resource_id', 'generation', 'database_target_id'}):
            raise ProviderWorkspaceError(
                'resource inspect request is invalid'
            )
        resource_id = request.get('resource_id')
        generation = request.get('generation')
        database_target_id = request.get('database_target_id', Ellipsis)
        if not isinstance(resource_id, str) or not resource_id:
            raise ProviderWorkspaceError('resource ID is required')
        if generation is not None and not isinstance(generation, str):
            raise ProviderWorkspaceError(
                'resource generation must be text'
            )
        context, endpoint, _root = self.endpoint_service.workspace(
            server, database_target_id=database_target_id,
        )
        return self.resource_service.inspect(
            context, ResourceRef(context.endpoint_id, resource_id),
            expected_generation=generation,
            provider_route=endpoint['route'],
        )

    def sql_builder(self, server, request):
        """Visual SQL builder (owner direction 2026-11-06, option b).

        ``options``: every builder option for the connected runtime, from
        the engine's ui_descriptors capabilities.json, and the cached
        catalog's relations with their columns. ``source``: the statement
        for a query model, written with the provider's own quoting; an
        option the engine lacks is refused. ``ddn``: server-computed SBN
        query & CTE dataflow workspace, layout, stages and fan-out warnings.
        ``preview_stage``: bounded read-only stage preview execution through
        DataStudioService for a CTE stage or final query.
        """
        from ..sdk.browse import path_columns
        from ..sdk.sql_builder import (
            build,
            build_stage_preview,
            build_with_params,
            relations,
            resolve_options,
        )
        from .query_builder_ddn import build_query_builder_ddn
        if not isinstance(request, dict):
            raise ProviderWorkspaceError('SQL builder request is invalid')
        op = request.get('operation')
        allowed_by_op = {
            'options': {'operation', 'model', 'database_target_id'},
            'source': {'operation', 'model', 'values', 'database_target_id'},
            'parse': {'operation', 'sql', 'database_target_id'},
            'ddn': {
                'operation',
                'model',
                'join_cardinalities',
                'database_target_id',
            },
            'preview_stage': {
                'operation',
                'model',
                'stage',
                'limit',
                'database_target_id',
            },
            'explain': {'operation', 'model', 'database_target_id'},
        }
        if op not in allowed_by_op or (set(request) - allowed_by_op[op]):
            raise ProviderWorkspaceError('SQL builder request is invalid')
        context, endpoint, root = self.endpoint_service.workspace(
            server,
            database_target_id=request.get('database_target_id', Ellipsis))
        declared = sql_builder_declaration(endpoint)
        if not declared:
            raise ProviderWorkspaceError(
                'The SQL builder is not available for this connection.')
        version = ((endpoint.get('verified_runtime') or {}).get('version') or
                   (endpoint.get('declared_runtime') or {}).get('version'))
        available = resolve_options(declared, version)
        provider = self.endpoint_service.provider_registry.resolve(
            context).instance
        try:
            names = provider.sql_builder_names()
        except Exception as exc:
            raise ProviderWorkspaceError(str(exc)) from None
        if op == 'parse':
            # SQL text to the model (SQ-14): what it cannot read is reported
            # with a fidelity of 'none', never guessed.
            from ..sdk.sql_parser import parse
            return parse(request.get('sql'))
        if op == 'source':
            # SqlBuilderError reaches the user: the workspace route returns
            # its text (the option and why), unlike other workspace errors.
            if request.get('values') is not None:
                if not isinstance(request['values'], dict):
                    raise ProviderWorkspaceError(
                        'SQL builder request is invalid')
                source, bound = build_with_params(
                    request.get('model'), names, available,
                    provider.sql_builder_dialect(), request['values'])
                return {'source': source, 'parameters': bound,
                        'language_profile': provider.profile.language_profile}
            source = build(request.get('model'), names, available,
                           provider.sql_builder_dialect())
            return {'source': source,
                    'language_profile': provider.profile.language_profile}
        if op == 'ddn':
            try:
                return build_query_builder_ddn(
                    request.get('model'),
                    join_cardinalities=request.get('join_cardinalities'),
                )
            except ValueError as exc:
                raise ProviderWorkspaceError(str(exc)) from None
        if op == 'explain':
            # SQ-19: the engine's own plan for the statement the builder writes, where the engine has one. The statement is
            # written by the one generator and prefixed with the dialect's EXPLAIN form; it is never run.
            prefix = provider.sql_builder_dialect().get('explain')
            if not prefix:
                raise ProviderWorkspaceError(
                    'This engine has no plan statement the builder can run; use the plan of its own tools.')
            source = build(request.get('model'), names, available,
                           provider.sql_builder_dialect())
            plan = ProviderWorkspaceService._execute_sql_builder_preview(
                self, context, endpoint, provider, f'{prefix} {source}', 500)
            return {'source': source, 'explain': prefix,
                    'language_profile': provider.profile.language_profile, **plan}
        if op == 'preview_stage':
            limit = request.get('limit', 50)
            if type(limit) is not int or not (1 <= limit <= 100):
                raise ProviderWorkspaceError(
                    'Stage preview limit must be an integer from 1 to 100.')
            stage = request.get('stage')
            if stage is not None and (
                not isinstance(stage, str) or not stage.strip()
            ):
                raise ProviderWorkspaceError(
                    'Stage preview stage must be a CTE name or null.')
            source = build_stage_preview(
                request.get('model'),
                stage.strip() if isinstance(stage, str) else None,
                names,
                available,
                provider.sql_builder_dialect(),
                limit=limit,
            )
            preview = ProviderWorkspaceService._execute_sql_builder_preview(
                self, context, endpoint, provider, source, limit
            )
            return {
                'stage': stage.strip() if isinstance(stage, str) else None,
                'source': source,
                'language_profile': provider.profile.language_profile,
                **preview,
            }
        catalog, continuation, generation = [], None, None
        while True:
            page = self.resource_service.list_page(
                context, root, page_size=500, cursor=continuation,
                expected_generation=generation,
                provider_route=endpoint['route'],
            ).to_dict()
            catalog.extend(page['items'])
            generation = page['generation']
            continuation = page.get('next_cursor')
            if continuation is None:
                break
        return {'runtime_version': version, 'options': available,
                'explain': bool(provider.sql_builder_dialect().get('explain')),
                'relations': relations(
                    catalog, declared['relation_kinds'],
                    lambda resource: path_columns(resource, catalog))}

    def _execute_sql_builder_preview(
        self, context, endpoint, provider, source, limit
    ):
        """Execute a compiled read-only SQL builder preview with cleanup."""
        studio = getattr(self, 'studio_service', None)
        results = getattr(self, 'result_service', None)
        if studio is None:
            raise ProviderWorkspaceError(
                'Live stage preview is not available in this workspace.'
            )
        language = getattr(
            getattr(provider, 'profile', None), 'language_profile', None
        )
        if not language:
            raise ProviderWorkspaceError(
                'Provider has no SQL language profile for stage preview.'
            )
        session_id = None
        result_id = None
        try:
            opened = studio.open_session(context, endpoint, language)
            session_id = opened['provider_session']['session_id']
            submitted = studio.execute(
                context,
                session_id,
                source,
                output_policy={'redact_keys': []},
            )
            occurrence_id = submitted['occurrence_id']
            polled = None
            pages = {}          # a columnar result (DuckDB) arrives as pages, one per poll
            for _ in range(200):
                polled = studio.poll(context, occurrence_id)
                _collect_columnar_page(pages, polled.get('result'))
                op_state = polled.get('operation') or {}
                if op_state.get('terminal'):
                    break
                time.sleep(0.025)
            if polled is None or not (polled.get('operation') or {}).get(
                'terminal'
            ):
                try:
                    studio.request_cancel(context, occurrence_id)
                except Exception:
                    pass
                raise ProviderWorkspaceError(
                    'Stage preview timed out and cancellation was requested.'
                )
            op_info = polled.get('operation') or {}
            if op_info.get('status') in ('failed', 'cancelled', 'error'):
                err_msg = (
                    (polled.get('error') or {}).get('message')
                    or op_info.get('message')
                    or 'Stage preview execution failed.'
                )
                raise ProviderWorkspaceError(str(err_msg))
            raw_result = polled.get('result')
            if raw_result is None:
                raise ProviderWorkspaceError(
                    'Stage preview completed without returning a result set.'
                )
            if raw_result.get('result_kind') == 'columnar':
                read = _columnar_rows(pages, raw_result, 'duckdb')
                rows = [list(row) for row in read['rows']]
                return {
                    'columns': read['columns'],
                    'rows': rows[:limit],
                    'row_count': min(len(rows), limit),
                    'truncated': len(rows) > limit,
                }
            if results is not None:
                renderer = provider.select_renderer(copy.deepcopy(raw_result))
                descriptor = studio.admit_result(
                    context,
                    occurrence_id,
                    renderer.get('capability_ids', ()),
                )
                result_id = descriptor['result_id']
                rendered = results.render(
                    result_id,
                    page_size=limit,
                    endpoint_id=context.endpoint_id,
                )
                view_model = rendered.get('view_model') or {}
                page_meta = rendered.get('page') or {}
                col_defs = (
                    view_model.get('columns')
                    or (raw_result.get('schema') or {}).get('columns')
                    or []
                )
                raw_rows = (
                    view_model.get('rows')
                    if 'rows' in view_model
                    else (view_model.get('records') or [])
                )
                sampled_total = int(
                    page_meta.get('sampled_count', len(raw_rows))
                )
            else:
                col_defs = (raw_result.get('schema') or {}).get('columns') or []
                raw_rows = (
                    raw_result.get('rows')
                    if 'rows' in raw_result
                    else (raw_result.get('records') or [])
                )
                sampled_total = len(raw_rows)

            col_names = [
                str(c.get('name', c.get('key', '')))
                if isinstance(c, dict)
                else str(c)
                for c in col_defs
            ]
            col_keys = [
                str(c.get('key', c.get('name', '')))
                if isinstance(c, dict)
                else str(c)
                for c in col_defs
            ]
            norm_rows = []
            for row in list(raw_rows)[:limit]:
                if isinstance(row, dict):
                    if not col_keys:
                        col_keys = [str(k) for k in row.keys()]
                        col_names = list(col_keys)
                    norm_rows.append([row.get(k) for k in col_keys])
                elif isinstance(row, (list, tuple)):
                    norm_rows.append(list(row))
                else:
                    norm_rows.append([row])
            return {
                'columns': col_names,
                'rows': norm_rows,
                'row_count': len(norm_rows),
                'truncated': (
                    sampled_total > len(norm_rows)
                    or not raw_result.get('complete', True)
                ),
            }
        except ProviderWorkspaceError:
            raise
        except Exception as exc:
            raise ProviderWorkspaceError(
                f'Stage preview failed: {exc}'
            ) from None
        finally:
            if result_id is not None and results is not None:
                release_fn = getattr(results, 'release', None)
                if callable(release_fn):
                    try:
                        release_fn(result_id, endpoint_id=context.endpoint_id)
                    except Exception:
                        pass
            if session_id is not None:
                try:
                    studio.close_session(context, session_id)
                except Exception:
                    pass

    def catalog_diagram(self, server, request):
        """One database's relations for To Diagram (catalog_diagrams)."""
        from .catalog_diagrams import catalog_diagram
        try:
            return catalog_diagram(self, server, request)
        except ValueError as error:
            raise ProviderWorkspaceError(str(error)) from None

    def catalog_model(self, server, request):
        """One database's tables and keys for the ERD designer's import."""
        from .catalog_diagrams import catalog_model
        try:
            return catalog_model(self, server, request)
        except ValueError as error:
            raise ProviderWorkspaceError(str(error)) from None

    def native_forms(self, server, request):
        """The provider-native lifecycle forms of one resource kind.

        Owner decision 2026-11-11 (option 1): a kind that has no form in the
        descriptor bundle is edited with the form its provider declares in
        the visual-administration catalog, so the client falls back to it.
        """
        if not isinstance(request, dict) or set(request).difference({
                'resource_kind', 'database_target_id'}):
            raise ProviderWorkspaceError('native form request is invalid')
        kind = request.get('resource_kind')
        if not isinstance(kind, str) or not kind:
            raise ProviderWorkspaceError('resource kind is required')
        context, _endpoint, _root = self.endpoint_service.workspace(
            server,
            database_target_id=request.get('database_target_id', Ellipsis),
        )
        binding = self.endpoint_service.provider_registry.resolve(context)
        describe_admin = getattr(
            binding.instance, 'visual_admin_descriptor', None)
        catalog = describe_admin() if callable(describe_admin) else None
        operations = []
        for item in (catalog or {}).get('objects', []):
            if item.get('resource_kind') != kind:
                continue
            for operation in item.get('operations', []):
                form = operation.get('form') or {}
                if (operation.get('execution_route') != 'provider-native' or
                        not isinstance(form.get('fields'), list)):
                    continue
                operations.append({
                    'operation_id': operation.get('operation_id'),
                    'title': form.get('title') or operation.get('title'),
                    'fields': copy.deepcopy(form['fields']),
                    'notes': form.get('notes'),
                    'confirmation_required': bool(
                        operation.get('confirmation_required')),
                    'target_required': operation.get(
                        'target_required', True) is not False,
                })
        return {'resource_kind': kind, 'operations': operations}

    def browse_source(self, server, request):
        """Editor text reading one resource's records (Browse data).

        Owner direction 2026-11-06. The resource must be in this endpoint's
        cached generation; the provider builds the text and nothing runs.
        """
        if not isinstance(request, dict) or set(request).difference({
                'resource_id', 'database_target_id', 'language_profile',
                'client_sql_dialect', 'script'}):
            raise ProviderWorkspaceError('browse data request is invalid')
        options = {}
        if isinstance(request.get('language_profile'), str):
            options['language_profile'] = request['language_profile']
        # A script (insert, update, delete) instead of the browse read
        # (M7, 2026-11-11); the provider decides which it offers.
        if isinstance(request.get('script'), str) and request['script']:
            options['script'] = request['script']
        if request.get('client_sql_dialect') in (1, 3):
            options['client_sql_dialect'] = request['client_sql_dialect']
        resource_id = request.get('resource_id')
        if not isinstance(resource_id, str) or not resource_id:
            raise ProviderWorkspaceError('resource ID is required')
        context, endpoint, root = self.endpoint_service.workspace(
            server,
            database_target_id=request.get('database_target_id', Ellipsis),
        )
        # The tree's own cached pages (read once if the cache is cold).
        catalog, continuation, generation = [], None, None
        while True:
            page = self.resource_service.list_page(
                context, root, page_size=500, cursor=continuation,
                expected_generation=generation,
                provider_route=endpoint['route'],
            ).to_dict()
            catalog.extend(page['items'])
            generation = page['generation']
            continuation = page.get('next_cursor')
            if continuation is None:
                break
        return self.resource_service.browse_source(
            context, ResourceRef(context.endpoint_id, resource_id),
            provider_route=endpoint['route'], options=options,
            catalog=tuple(catalog),
        )

    def semantic_model_action(self, server, action, request):
        """Apply an endpoint-scoped semantic-model lifecycle action."""
        if self.semantic_model_service is None:
            raise ProviderWorkspaceError(
                'semantic model service is not initialized'
            )
        if not isinstance(request, dict):
            raise ProviderWorkspaceError(
                'semantic model request must be an object'
            )
        context, _endpoint, _root = self.endpoint_service.workspace(server)
        user_id = self._principal_id(server)
        service = self.semantic_model_service
        if action == 'semantic_model_list':
            return {'items': service.list(user_id, context.endpoint_id)}
        if action == 'semantic_model_get':
            return service.get(user_id, context.endpoint_id,
                               request.get('model_id'))
        if action == 'semantic_model_create':
            return service.create(user_id, context.endpoint_id,
                                  self._semantic_definition(
                                      context, request.get('definition')
                                  ))
        if action == 'semantic_model_update':
            return service.update(
                user_id, context.endpoint_id, request.get('model_id'),
                request.get('expected_revision'), self._semantic_definition(
                    context, request.get('definition')
                )
            )
        if action == 'semantic_model_status':
            return service.set_status(
                user_id, context.endpoint_id, request.get('model_id'),
                request.get('expected_revision'), request.get('status')
            )
        if action == 'semantic_model_clone':
            return service.clone(
                user_id, context.endpoint_id, request.get('model_id'),
                request.get('name')
            )
        if action == 'semantic_model_delete':
            return service.delete(
                user_id, context.endpoint_id, request.get('model_id'),
                request.get('expected_revision')
            )
        if action == 'semantic_model_history':
            return {'items': service.history(
                user_id, context.endpoint_id, request.get('model_id')
            )}
        if action == 'semantic_model_compare':
            return service.compare(
                user_id, context.endpoint_id, request.get('model_id'),
                request.get('left_revision'), request.get('right_revision')
            )
        if action == 'semantic_model_validate':
            return service.validate(self._semantic_definition(
                context, request.get('definition')
            ))
        if action == 'semantic_model_lineage':
            return service.lineage(self._semantic_definition(
                context, request.get('definition')
            ))
        if action in {
            'semantic_query_compile', 'semantic_query_execute',
            'semantic_query_diagnostics',
        }:
            return self._semantic_query_action(
                server, context, action, request
            )
        if action == 'semantic_materialization_plan':
            return self._semantic_materialization_plan(
                server, context, request
            )
        if action == 'semantic_model_capabilities':
            return self._semantic_workspace_catalog(server, context)
        if action == 'semantic_model_migrate':
            return self._semantic_model_migrate(user_id, context, request)
        raise ProviderWorkspaceError('semantic model action is unavailable')

    def _semantic_workspace_catalog(self, server, context):
        """Capabilities, delivery profiles and grants for the Models view.

        The same blocks the workspace bootstrap carries under
        ``semantic_models``, available on their own so the BI module does
        not need the legacy workspace payload.
        """
        binding = self.endpoint_service.provider_registry.resolve(context)
        user_id = self._principal_id(server)
        scheduler = self.report_scheduler_service
        return {
            'capabilities': self._semantic_capabilities(binding.instance),
            'delivery': self.report_delivery_service.catalog()
            if self.report_delivery_service is not None else {
                'manual_delivery': False, 'profiles': [],
                'automatic_scheduling': False,
            },
            'scheduler': scheduler.catalog() if scheduler is not None else {
                'automatic_scheduling': False,
            },
            'delegations': scheduler.list_grants(
                user_id, context.endpoint_id
            ) if scheduler is not None else [],
        }

    def _semantic_model_migrate(self, user_id, context, request):
        """Copy model dashboards and visualizations into BI objects."""
        from pgadmin.cdeadmin.bi.model_migration import ModelMigration
        if self.bi_service is None:
            raise ProviderWorkspaceError('BI service is not initialized')
        dry_run = request.get('dry_run', True)
        accept_loss = request.get('accept_loss', False)
        if not isinstance(dry_run, bool) or not isinstance(
                accept_loss, bool):
            raise ProviderWorkspaceError(
                'dry_run and accept_loss must be booleans'
            )
        migration = ModelMigration(
            self.semantic_model_service, self.bi_service,
            getattr(self.bi_service, 'dashboards', None)
        )
        return migration.run(
            user_id, context.endpoint_id, request.get('model_id'),
            dry_run=dry_run, accept_loss=accept_loss,
            collection_id=request.get('collection_id')
        )

    def bi_action(self, server, action, request):
        """Apply a saved-question, collection, dashboard or sharing action.

        Authorization is central (``BIAccess``): the service methods receive
        only the caller's principal and the endpoint, never a pre-filtered
        owner scope.  Execution always uses the caller's own workspace
        context, so sharing never lends out the owner's connection.
        """
        service = self.bi_service
        if service is None:
            raise ProviderWorkspaceError('BI service is not initialized')
        if not isinstance(request, dict):
            raise ProviderWorkspaceError('BI request must be an object')
        context, _endpoint, _root = self.endpoint_service.workspace(server)
        user_id = self._principal_id(server)
        endpoint_id = context.endpoint_id
        qid = request.get('question_id')
        revision = request.get('expected_revision')
        if action == 'bi_collection_list':
            return {'items': service.list_collections(user_id, endpoint_id)}
        if action == 'bi_collection_create':
            return service.create_collection(
                user_id, request.get('collection'), endpoint_id)
        if action == 'bi_collection_update':
            return service.update_collection(
                user_id, request.get('collection_id'),
                request.get('collection'), endpoint_id)
        if action == 'bi_collection_delete':
            return service.delete_collection(
                user_id, request.get('collection_id'), endpoint_id)
        if action.startswith('bi_job_'):
            return self._bi_job_action(server, action, request, context,
                                       _endpoint)
        if action == 'pm_people_read':
            return self._pm_people_read(request, context, _endpoint)
        if action in self._BI_SHARING_ACTIONS:
            return self._bi_sharing_action(service, action, request,
                                           user_id, endpoint_id)
        if action.startswith(('bi_alert_', 'bi_notification_')):
            return self._bi_alert_action(
                server, action, request, context, _endpoint, user_id,
                endpoint_id)
        if action.startswith('bi_embed_'):
            return self._bi_embed_action(
                server, action, request, user_id, endpoint_id)
        if action == 'bi_question_list':
            filters = {'collection_id': request['collection_id']} if (
                'collection_id' in request) else {}
            return {'items': service.list_questions(
                user_id, endpoint_id, **filters)}
        if action == 'bi_question_get':
            return service.get_question(user_id, endpoint_id, qid)
        if action == 'bi_question_create':
            return service.create_question(
                user_id, endpoint_id, request.get('question'))
        if action == 'bi_question_update':
            return service.update_question(
                user_id, endpoint_id, qid, revision, request.get('question'))
        if action == 'bi_question_status':
            return service.set_status(
                user_id, endpoint_id, qid, revision, request.get('status'))
        if action == 'bi_question_move':
            return service.move_question(
                user_id, endpoint_id, qid, revision,
                request.get('collection_id'))
        if action == 'bi_question_clone':
            return service.clone_question(
                user_id, endpoint_id, qid, request.get('name'))
        if action == 'bi_question_delete':
            return service.delete_question(user_id, endpoint_id, qid,
                                           revision)
        if action == 'bi_question_history':
            return {'items': service.history(user_id, endpoint_id, qid)}
        if action == 'bi_question_revision':
            return service.revision(user_id, endpoint_id, qid,
                                    request.get('revision'))
        if action == 'bi_question_compile':
            binding = self.endpoint_service.provider_registry.resolve(context)
            return service.compile(
                binding.instance, user_id, endpoint_id, question_id=qid,
                definition=request.get('question'),
                parameters=request.get('parameters'),
                revision=request.get('revision'),
                security_context={'claims': {'user_id': user_id}})
        return self._bi_extended_action(
            service, action, request, context, _endpoint, user_id,
            endpoint_id, qid, revision)

    # BI jobs: catalog, preview and cache refresh over the user's own connection -------------------------------------
    @contextlib.contextmanager
    def _bi_job_run(self, context, endpoint, provider):
        """Yield ``(run, engine)``: a read-only ``run(sql, params)`` over one session of the caller's connection.

        The session is the caller's (the same one the SQL Editor opens), so a job never lends out anyone's credentials.
        Only SELECT statements are accepted; the statements come from ``bi_jobs.query`` and ``bi_jobs.catalog``.
        """
        descriptor = provider.semantic_model_descriptor()
        language, engine = descriptor.get('language_profile'), descriptor.get('engine_id')
        if not language or not engine:
            raise ProviderWorkspaceError('this connection has no query language for BI jobs')
        studio = self.studio_service
        opened = studio.open_session(context, endpoint, language)
        session_id = opened['provider_session']['session_id']

        def run(sql, params):
            text = str(sql).lstrip()
            if not text.upper().startswith('SELECT') or ';' in text:
                raise ProviderWorkspaceError('BI jobs run only single SELECT statements')
            submitted = studio.execute(context, session_id, sql, parameters=list(params or []) or None)
            occurrence_id = submitted['occurrence_id']
            polled = None
            pages = {}          # columnar results (DuckDB) arrive as pages, one per poll
            for _ in range(2000):
                polled = studio.poll(context, occurrence_id)
                _collect_columnar_page(pages, polled.get('result'))
                if polled['operation']['terminal']:
                    break
                time.sleep(0.02)
            else:
                try:
                    studio.request_cancel(context, occurrence_id)
                except Exception:
                    pass
                raise ProviderWorkspaceError('the query timed out and cancellation was requested')
            result = polled.get('result')
            if not result:
                raise ProviderWorkspaceError('the query returned no result')
            if result.get('result_kind') == 'columnar':
                return _columnar_rows(pages, result, engine)
            renderer = provider.select_renderer(copy.deepcopy(result))
            descriptor = studio.admit_result(context, occurrence_id, renderer.get('capability_ids', ()))
            result_id = descriptor['result_id']
            try:
                schema, records = self.result_service.raw_records(result_id, endpoint_id=context.endpoint_id)
            finally:
                try:
                    self.result_service.release(result_id, endpoint_id=context.endpoint_id)
                except Exception:
                    pass
            described = (schema or {}).get('columns', [])
            columns = [c.get('name') if isinstance(c, dict) else str(c) for c in described]
            types = [(c.get('native_type') or c.get('type') or '') if isinstance(c, dict) else '' for c in described]
            rows = [(tuple(r[c] for c in columns) if all(c in r for c in columns) else tuple(r.values()))
                    if isinstance(r, dict) else tuple(r) for r in records]
            return {'columns': columns, 'rows': rows, 'types': types}
        try:
            yield run, engine
        finally:
            try:
                studio.close_session(context, session_id)
            except Exception:
                pass

    def _bi_written(self, endpoint, provider, datasource, values):
        """A query datasource with its statement written for this connection (SQ-02: the one generator).

        A structured query is written from the provider's own names, the engine's declared options and its dialect, with the
        job's parameter values bound (never spliced). SQL text is the author's and is kept as it is. A datasource that is not a
        query is returned unchanged.
        """
        from ..sdk.sql_builder import SqlBuilderError, build_with_params, resolve_options
        obj = datasource.get('object') if isinstance(datasource, dict) else None
        if not isinstance(obj, dict) or obj.get('kind') != 'query' or datasource.get('run') == 'local':
            return datasource
        if obj.get('model') is None:
            return {**datasource, 'object': {**obj, 'written': (str(obj['sql']).strip().rstrip(';'), [])}}
        declared = sql_builder_declaration(endpoint)
        if not declared:
            raise ProviderWorkspaceError('The SQL builder is not available for this connection.')
        version = ((endpoint.get('verified_runtime') or {}).get('version') or
                   (endpoint.get('declared_runtime') or {}).get('version'))
        options = resolve_options(declared, version)
        if obj['model'].get('with') and not options['cte.derived']['available']:
            # a datasource is read as a derived table, and this engine takes no WITH inside one (SQ-08)
            raise ProviderWorkspaceError(
                'A query datasource with WITH cannot be read through this connection: ' +
                options['cte.derived']['reason'] + ' Run it locally over cached copies, or write it without WITH.')
        try:
            written, bound = build_with_params(
                obj['model'], provider.sql_builder_names(), options,
                provider.sql_builder_dialect(), dict(values or {}))
        except SqlBuilderError as exc:
            raise ProviderWorkspaceError(str(exc)) from None
        return {**datasource, 'object': {**obj, 'written': (written, list(bound or []))}}

    def _pm_people_read(self, request, context, endpoint):
        """Project Manager people directory: the rows of the table or view a source names, read through the caller's own connection session (read-only, one SELECT per
        window, the same reader the BI jobs use). Returns ``{'columns', 'rows'}`` with each row keyed by column name; the caller plans and applies them
        (``work_store/people.py``). At most 50,000 rows."""
        from pgadmin.cdeadmin.bi_jobs import remote_reader as rr
        from pgadmin.cdeadmin.bi_jobs.errors import BIJobError
        name = str(request.get('object') or '').strip()
        columns = [str(c).strip() for c in (request.get('columns') or []) if str(c).strip()]
        if not name or not columns:
            raise ProviderWorkspaceError('Say which table or view to read and which columns.')
        binding = self.endpoint_service.provider_registry.resolve(context)
        datasource = {'name': 'people', 'object': {'kind': 'table', 'name': name}, 'columns': [{'name': c} for c in columns]}
        try:
            with self._bi_job_run(context, endpoint, binding.instance) as (run, engine):
                rows = list(rr.QueryReader(run, engine).rows(datasource, columns=columns, limit=50000))
        except BIJobError as exc:
            raise ProviderWorkspaceError(str(exc)) from None
        return {'columns': columns, 'rows': rows}

    def _bi_job_action(self, server, action, request, context, endpoint):
        from flask import current_app
        from pgadmin.cdeadmin.bi_jobs import remote_reader as rr
        from pgadmin.cdeadmin.bi_jobs.datasource import normalize_datasource
        from pgadmin.cdeadmin.bi_jobs.errors import BIJobError
        binding = self.endpoint_service.provider_registry.resolve(context)
        try:
            if isinstance(request.get('datasource'), dict):
                request = dict(request, datasource=self._bi_written(
                    endpoint, binding.instance, request['datasource'], request.get('values')))
            with self._bi_job_run(context, endpoint, binding.instance) as (run, engine):
                if action == 'bi_job_catalog':
                    return {'engine': engine, 'objects': rr.list_objects(run, engine)}
                if action == 'bi_job_columns':
                    schema, name = rr.split_name(str(request.get('name') or ''))
                    return {'engine': engine, 'columns': rr.describe_object(run, engine, request.get('schema') or schema, name)}
                if action == 'bi_job_preview':
                    ds = normalize_datasource(request.get('datasource'))
                    return dict(rr.preview(run, ds, engine, limit=request.get('limit', rr.PREVIEW_ROWS),
                                           values=request.get('values')), engine=engine)
                if action == 'bi_job_refresh':
                    from pgadmin.cdeadmin.bi_jobs.cache_engine import CacheEngine
                    ds = normalize_datasource(request.get('datasource'))
                    from pgadmin.cdeadmin.bi_jobs.routes import store_for_app as bi_local_store
                    store = bi_local_store(current_app)
                    engine_obj = CacheEngine(store, rr.QueryReader(run, engine, values=request.get('values')))
                    started = time.monotonic()
                    result = engine_obj.refresh(str(request.get('job_id') or ''), ds, trigger=str(request.get('trigger') or 'manual'))
                    from . import activity_hooks
                    activity_hooks.job_refresh(server, request.get('job_id'), result, int((time.monotonic() - started) * 1000))
                    return dict(result, engine=engine)
        except BIJobError as exc:
            raise ProviderWorkspaceError(str(exc)) from None
        raise ProviderWorkspaceError('BI job action is unavailable')

    def _bi_alert_action(self, server, action, request, context, endpoint,
                         user_id, endpoint_id):
        """Alerts, subscriptions and in-app notifications (analytics_alerts.rst).

        A dry run uses the caller's own interactive context; every real
        evaluation happens in the worker with the owner's delegation.
        """
        alerts = self.bi_alert_service
        if alerts is None or action not in alerts.ACTIONS:
            raise ProviderWorkspaceError('BI action is unavailable')

        def runtime():
            binding = self.endpoint_service.provider_registry.resolve(
                context)
            return binding.instance, context, endpoint

        return alerts.handle(
            action, request, user_id=user_id, endpoint_id=endpoint_id,
            server=server, runtime=runtime)

    def _bi_embed_action(self, server, action, request, user_id,
                         endpoint_id):
        """Signed embedding management (analytics_embedding.rst).

        Authenticated like every ``bi_*`` action.  Only the unauthenticated
        blueprint in ``bi/embed_public.py`` serves the embedded views, and it
        never goes through here.
        """
        embeds = self.bi_embed_service
        if embeds is None or action not in embeds.ACTIONS:
            raise ProviderWorkspaceError('BI action is unavailable')
        from flask import has_request_context, url_for

        def frame_url(embed_id):
            if has_request_context():
                try:
                    return url_for('cdeadmin_bi_embed.frame',
                                   embed_id=embed_id)
                except Exception:
                    pass
            return '/cdeadmin/embed/%s/frame' % embed_id

        return embeds.handle(
            action, request, user_id=user_id, endpoint_id=endpoint_id,
            server=server, frame_url=frame_url)

    _BI_SHARING_ACTIONS = frozenset((
        'bi_access_get', 'bi_grant_list', 'bi_grant_add', 'bi_grant_update',
        'bi_grant_remove', 'bi_access_inherit', 'bi_transfer_owner',
        'bi_shared_with_me', 'bi_principal_search', 'bi_audit_list',
    ))

    def _bi_sharing_action(self, service, action, request, user_id,
                           endpoint_id):
        """Grants, effective access, ownership transfer and discovery."""
        access = service.access
        if action == 'bi_shared_with_me':
            return service.shared_with_me(user_id, endpoint_id)
        if action == 'bi_principal_search':
            return {'items': access.search_principals(
                user_id, request.get('text'), request.get('kinds'),
                request.get('limit'))}
        kind, rid = request.get('resource_type'), request.get('resource_id')
        if kind not in ('collection', 'question', 'dashboard') or not (
                isinstance(rid, str)):
            raise ProviderWorkspaceError('BI action is unavailable')
        if action == 'bi_access_get':
            return access.effective_access(user_id, kind, endpoint_id, rid)
        if action == 'bi_grant_list':
            return access.list_grants(user_id, kind, endpoint_id, rid)
        if action == 'bi_grant_add':
            return access.add_grant(
                user_id, kind, endpoint_id, rid,
                request.get('principal_type'), request.get('principal_id'),
                request.get('level'))
        if action == 'bi_grant_update':
            return access.update_grant(
                user_id, kind, endpoint_id, rid, request.get('grant_id'),
                request.get('level'))
        if action == 'bi_grant_remove':
            return access.remove_grant(user_id, kind, endpoint_id, rid,
                                       request.get('grant_id'))
        if action == 'bi_access_inherit':
            return access.set_inherit(user_id, kind, endpoint_id, rid,
                                      request.get('inherit'))
        if action == 'bi_audit_list':
            return {'items': access.audit_trail(user_id, kind, endpoint_id,
                                                rid)}
        return service.transfer_owner(
            user_id, endpoint_id, kind, rid, request.get('new_owner_id'),
            request.get('confirm'))

    def _bi_extended_action(self, service, action, request, context,
                            endpoint, user_id, endpoint_id, qid, revision):
        """Execution, conversion and dashboard actions of ``bi_action``."""
        if action == 'bi_sql_to_question':
            from pgadmin.cdeadmin.bi.convert import sql_to_question
            return sql_to_question(
                request.get('sql'),
                name=request.get('name') or 'Converted question',
                parameter_types=request.get('parameter_types'),
                collection_id=request.get('collection_id'))
        dashboards = getattr(service, 'dashboards', None)
        if action in ('bi_dashboard_from_ddn', 'bi_dashboard_to_ddn'):
            from pgadmin.cdeadmin.bi import dashboard_ddn
            if action == 'bi_dashboard_from_ddn':
                return dashboard_ddn.ddn_to_dashboard(
                    request.get('snapshot'), name=request.get('name'))
            dashboard = request.get('dashboard')
            if request.get('dashboard_id') is not None:
                dashboard = dashboards.get(
                    user_id, endpoint_id, request['dashboard_id'])[
                        'definition']
            return dashboard_ddn.dashboard_to_ddn(
                dashboard, strict=bool(request.get('strict', False)))
        executor = getattr(service, 'executor', None)
        if action in ('bi_question_execute', 'bi_question_page',
                      'bi_question_export', 'bi_cache_info',
                      'bi_cache_invalidate'):
            if executor is None:
                raise ProviderWorkspaceError(
                    'BI execution is not initialized')
            if action == 'bi_question_execute':
                binding = self.endpoint_service.provider_registry.resolve(
                    context)
                return executor.run(
                    provider=binding.instance, context=context,
                    endpoint=endpoint, user_id=user_id, question_id=qid,
                    revision=request.get('revision'),
                    definition=request.get('question'),
                    parameters=request.get('parameters'),
                    page_size=request.get('page_size'),
                    bypass_cache=bool(request.get('bypass_cache')),
                    ttl_seconds=request.get('cache_ttl_seconds'))
            if action == 'bi_question_page':
                return executor.page(
                    user_id, endpoint_id, request.get('result_id'),
                    cursor=request.get('cursor'),
                    page_size=request.get('page_size'))
            if action == 'bi_question_export':
                export_format = request.get('format')
                exported = executor.export(
                    user_id, endpoint_id, request.get('result_id'),
                    export_format)
                content = exported.pop('content')
                return {
                    **exported,
                    'content_base64': base64.b64encode(content).decode(
                        'ascii'),
                    'media_type': self._export_media_type(export_format),
                    'filename': 'cdeadmin-question-' + str(
                        request.get('result_id')) + '.' + str(export_format),
                }
            if action == 'bi_cache_info':
                return {'items': executor.cache_info(user_id, endpoint_id)}
            # Owner-scoped: a principal can only drop its own entries.
            return {'released': executor.invalidate(
                user_id=user_id, endpoint_id=endpoint_id,
                question_id=qid, result_id=request.get('result_id'))}
        if dashboards is not None and action.startswith('bi_dashboard_'):
            did = request.get('dashboard_id')
            simple = {
                'bi_dashboard_get': lambda: dashboards.get(
                    user_id, endpoint_id, did),
                'bi_dashboard_create': lambda: dashboards.create(
                    user_id, endpoint_id, request.get('dashboard')),
                'bi_dashboard_update': lambda: dashboards.update(
                    user_id, endpoint_id, did, revision,
                    request.get('dashboard')),
                'bi_dashboard_status': lambda: dashboards.set_status(
                    user_id, endpoint_id, did, revision,
                    request.get('status')),
                'bi_dashboard_move': lambda: dashboards.move(
                    user_id, endpoint_id, did, revision,
                    request.get('collection_id')),
                'bi_dashboard_clone': lambda: dashboards.clone(
                    user_id, endpoint_id, did, request.get('name')),
                'bi_dashboard_delete': lambda: dashboards.delete(
                    user_id, endpoint_id, did, revision),
                'bi_dashboard_history': lambda: {
                    'items': dashboards.history(user_id, endpoint_id, did)},
                'bi_dashboard_revision': lambda: dashboards.revision(
                    user_id, endpoint_id, did, request.get('revision')),
                'bi_dashboard_resolve': lambda: dashboards.resolve(
                    user_id, endpoint_id, did, request.get('filters'),
                    revision=request.get('revision')),
                'bi_dashboard_cross_filter': lambda: dashboards.cross_filter(
                    user_id, endpoint_id, did,
                    request.get('cross_filter_id'), request.get('row'),
                    request.get('filters')),
                'bi_dashboard_drill': lambda: dashboards.drill(
                    user_id, endpoint_id, did, request.get('drill_id'),
                    request.get('row'), request.get('filters')),
            }
            if action == 'bi_dashboard_list':
                filters = {'collection_id': request['collection_id']} if (
                    'collection_id' in request) else {}
                return {'items': dashboards.list(
                    user_id, endpoint_id, **filters)}
            if action in simple:
                return simple[action]()
            if action in ('bi_dashboard_run', 'bi_dashboard_card_run'):
                binding = self.endpoint_service.provider_registry.resolve(
                    context)
                common = dict(
                    provider=binding.instance, context=context,
                    endpoint=endpoint, user_id=user_id,
                    dashboard_id=did, filters=request.get('filters'),
                    revision=request.get('revision'),
                    page_size=request.get('page_size'),
                    bypass_cache=bool(request.get('bypass_cache')),
                    exclude=request.get('exclude') or ())
                if action == 'bi_dashboard_card_run':
                    return dashboards.run_card(
                        card_id=request.get('card_id'), **common)
                return dashboards.run(tab_id=request.get('tab_id'), **common)
        raise ProviderWorkspaceError('BI action is unavailable')

    def _semantic_definition(self, context, value):
        if not isinstance(value, dict):
            raise ProviderWorkspaceError(
                'semantic model definition must be an object'
            )
        definition = copy.deepcopy(value)
        binding = self.endpoint_service.provider_registry.resolve(context)
        capabilities = self.semantic_model_service.capabilities(
            binding.instance
        )
        expected = capabilities['analytical_profile']['semantic_family']
        declared = definition.get('semantic_family')
        if declared is None:
            definition['semantic_family'] = expected
        elif declared != expected:
            raise ProviderWorkspaceError(
                'semantic model family does not match the endpoint provider'
            )
        return definition

    def _semantic_materialization_plan(self, server, context, request):
        user_id = self._principal_id(server)
        record = self.semantic_model_service.get(
            user_id, context.endpoint_id, request.get('model_id')
        )
        model = record['definition']
        materialization_id = request.get('materialization_id')
        materialization = next((item for item in model.get(
            'materializations', []
        ) if item.get('id') == materialization_id), None)
        if materialization is None:
            raise ProviderWorkspaceError('materialization is unavailable')
        materialization = copy.deepcopy(materialization)
        if not materialization.get('target') and model.get('sources'):
            relation = model['sources'][0].get('relation', [])
            materialization['target'] = relation[:-1]
        axes = [item['id'] for item in model.get('dimensions', [])]
        query = {
            'axes': {'rows': axes, 'columns': [], 'pages': []},
            'measures': [item['id'] for item in model.get('measures', [])],
            'filters': [], 'totals': False, 'limit': 10000,
        }
        binding = self.endpoint_service.provider_registry.resolve(context)
        compiled = self.semantic_model_service.compile(
            binding.instance, model, query
        )
        callback = getattr(
            binding.instance, 'plan_semantic_materialization', None
        )
        if not callable(callback):
            raise ProviderWorkspaceError(
                'provider has no semantic materialization planner'
            )
        endpoint = self.endpoint_service.workspace(server)[1]
        return callback({
            'materialization': materialization,
            'compiled': compiled,
            '_provider_route': copy.deepcopy(endpoint['route']),
        })

    def _semantic_query_action(self, server, context, action, request):
        service = self.semantic_model_service
        user_id = self._principal_id(server)
        record = None
        if request.get('model_id'):
            record = service.get(
                user_id, context.endpoint_id, request['model_id']
            )
            model = record['definition']
        else:
            model = request.get('definition')
        query = request.get('query')
        binding = self.endpoint_service.provider_registry.resolve(context)
        security_context = {
            'claims': {'user_id': self._principal_id(server)},
        }
        if action == 'semantic_query_diagnostics':
            diagnostics = service.diagnostics(
                binding.instance, model, query,
                security_context=security_context,
            )
            diagnostics['reproducibility']['model_id'] = (
                record['model_id'] if record else None
            )
            diagnostics['reproducibility']['model_revision'] = (
                record['revision'] if record else None
            )
            return diagnostics
        compiled = service.compile(
            binding.instance, model, query,
            security_context=security_context,
        )
        compiled['reproducibility']['model_id'] = (
            record['model_id'] if record else None
        )
        compiled['reproducibility']['model_revision'] = (
            record['revision'] if record else None
        )
        response = {'compiled': compiled}
        if action == 'semantic_query_compile':
            return response
        session_id = request.get('session_id')
        if not isinstance(session_id, str) or not session_id:
            opened = self.studio_service.open_session(
                context, self.endpoint_service.workspace(server)[1],
                compiled['language_profile'],
            )
            session_id = opened['provider_session']['session_id']
            response['session_id'] = session_id
        occurrence = self.studio_service.execute(
            context, session_id, compiled['source'],
            parameters=compiled.get('parameters', {}),
            output_policy={'redact_keys': []},
        )
        response['occurrence'] = occurrence
        with self._semantic_lock:
            if len(self._semantic_executions) >= 1024:
                self._semantic_executions.pop(next(iter(
                    self._semantic_executions
                )))
            self._semantic_executions[occurrence['occurrence_id']] = {
                'endpoint_id': context.endpoint_id,
                'model': copy.deepcopy(model),
                'query': copy.deepcopy(query),
                'reproducibility': copy.deepcopy(
                    compiled['reproducibility']
                ),
            }
        return response

    def validate_visual_admin(self, server, request):
        return self._visual_admin_call(
            server, 'validate_visual_admin', request
        )

    def plan_visual_admin(self, server, request):
        return self._visual_admin_call(server, 'plan_visual_admin', request)

    def protected_password_result(self, server, request):
        from ..security.generated_passwords import for_app
        from flask import current_app
        if not isinstance(request, dict):
            raise ProviderWorkspaceError('Select a protected result action')
        request = dict(request)
        target = request.pop('database_target_id', Ellipsis)
        context, _endpoint, _root = self.endpoint_service.workspace(server, database_target_id=target)
        results = for_app(current_app._get_current_object(), context)
        if request.get('operation') == 'recover' and set(request) == {'operation', 'plan_id'}:
            return results.recover(request['plan_id'])
        if request.get('operation') == 'reveal' and set(request) == {'operation', 'reference_id', 'confirmed'} and request['confirmed'] is True:
            from ..security import service_for_app
            service = service_for_app(current_app).secrets
            with service.acquire(request['reference_id'], context, results.principal, 'reveal', expected_kind='password') as lease:
                return {'password': lease.use(lambda value: bytes(value).decode('utf8')), 'protected_result': True}
        raise ProviderWorkspaceError('Select recovery by plan or an explicitly confirmed password reveal')

    def apply_visual_admin(self, server, request):
        context, callback, payload = self._prepare_visual_admin_call(
            server, 'apply_visual_admin', request
        )
        try:
            from .mysql_backup_protection import capture_scope
            with capture_scope(self, context, self._principal_id(server)):
                result = callback(payload)
        except VisualAdminExecutionError as exc:
            self._record_visual_admin_audit(
                server, context, exc.operation
            )
            self._record_backup_proof(server, context, error=exc)
            # The provider may have applied the mutation before its response
            # was lost.  Force subsequent discovery to observe provider state
            # instead of serving a potentially stale cached resource tree.
            self.resource_service.invalidate(context)
            raise
        operation = result.get('control_operation')
        if isinstance(operation, dict):
            self._record_visual_admin_audit(server, context, operation)
        self._record_backup_proof(server, context, result=result)
        created_target = result.get('provider_result', {}).get(
            'endpoint_database_target'
        ) if isinstance(result.get('provider_result'), dict) else None
        if isinstance(created_target, dict):
            self._database_target_follow_up(
                result, 'register_created_database',
                lambda: self.endpoint_service.retain_created_database(
                    server, created_target),
            )
        dropped_target = result.get('provider_result', {}).get(
            'dropped_endpoint_database_target'
        ) if isinstance(result.get('provider_result'), dict) else None
        if isinstance(dropped_target, dict):
            self._database_target_follow_up(
                result, 'remove_dropped_database_registration',
                lambda: self.endpoint_service.delete_database_target(
                    server, dropped_target.get('target_id'), {
                        'confirmation': dropped_target.get('confirmation'),
                    }),
            )
        self.resource_service.invalidate(context)
        return result

    def _record_backup_proof(self, server, context, result=None, error=None):
        """Keep the backup or restore an operation declared with ``records`` performed (DM-OPS-06)."""
        try:
            operation = (error.operation if error is not None else
                         result.get('control_operation')) or {}
            kind = operation.get('resource_kind')
            name = operation.get('operation_kind')
            bundle = endpoint_descriptor_bundle({'identity': {'profile_id': context.profile_id}})
            records = next((row.get('records') for row in (bundle or {}).get('operations', ())
                            if row['resource_kind'] == kind and row['operation_id'] == name), None)
            if not records:
                return
            from pgadmin.cdeadmin.estate.records import BackupRecords, outcome_of
            outcome, detail = outcome_of(result, error)
            BackupRecords().add(
                self._principal_id(server), server.id, records, outcome, detail=detail,
                database=operation.get('target_display_name'))
        except Exception:  # noqa: BLE001 - the native operation already happened; never hide its receipt
            LOGGER.exception('The backup record could not be written')

    @staticmethod
    def _database_target_follow_up(result, action, callback):
        """Keep native execution and local registration outcomes distinct."""
        try:
            result['database_targets'] = callback()
            result.setdefault('workspace_follow_up', []).append({
                'action': action, 'state': 'complete',
            })
        except Exception as error:
            # The native operation already returned. Do not hide that receipt,
            # suggest replay, or compensate by dropping/recreating a database.
            result.setdefault('workspace_follow_up', []).append({
                'action': action, 'state': 'failed',
                'error_type': type(error).__name__,
                'automatic_mutation_retry': False,
                'message': (
                    'The provider response was recorded, but the local '
                    'database registration could not be synchronized. '
                    'Do not repeat the native operation. Refresh and review '
                    'the database and its connection registration separately.'
                ),
            })

    def plan_visual_admin_bulk(self, server, request):
        """Create bounded, provider-native previews for an ordered batch."""
        if not isinstance(request, dict) or set(request) != {'items'}:
            raise ProviderWorkspaceError('bulk plan request is invalid')
        items = request.get('items')
        if not isinstance(items, list) or not 1 <= len(items) <= 500:
            raise ProviderWorkspaceError(
                'bulk plan requires between 1 and 500 items'
            )
        validations = []
        for item in items:
            if not isinstance(item, dict):
                raise ProviderWorkspaceError('bulk plan item is invalid')
            validations.append(self.validate_visual_admin(server, item))
        if not all(item.get('valid') is True for item in validations):
            return {
                'schema': 'cdeadmin.visual-admin.bulk-plan.v1',
                'item_count': len(items),
                'ready': False,
                'atomicity': 'not-claimed',
                'automatic_retry': False,
                'validations': validations,
                'plans': [],
            }
        plans = []
        for index, item in enumerate(items):
            plan = self.plan_visual_admin(server, item)
            plans.append({'index': index, 'plan': plan})
        ready = all(
            item['plan'].get('state') == 'ready' and
            item['plan'].get('execution_available') is True
            for item in plans
        )
        return {
            'schema': 'cdeadmin.visual-admin.bulk-plan.v1',
            'item_count': len(plans),
            'ready': ready,
            'atomicity': 'not-claimed',
            'automatic_retry': False,
            'plans': plans,
        }

    def apply_visual_admin_bulk(self, server, request):
        """Apply an explicitly confirmed ordered batch without retry."""
        if not isinstance(request, dict) or set(request) != {
                'plans', 'confirmed'}:
            raise ProviderWorkspaceError('bulk apply request is invalid')
        plans = request.get('plans')
        if request.get('confirmed') is not True:
            raise ProviderWorkspaceError(
                'bulk apply requires explicit confirmation'
            )
        if not isinstance(plans, list) or not 1 <= len(plans) <= 500:
            raise ProviderWorkspaceError(
                'bulk apply requires between 1 and 500 plans'
            )
        results = []
        failed_index = None
        for index, item in enumerate(plans):
            if not isinstance(item, dict) or set(item) != {
                    'plan_id', 'plan_digest'}:
                raise ProviderWorkspaceError('bulk apply plan is invalid')
            try:
                result = self.apply_visual_admin(server, {
                    **item, 'confirmed': True,
                })
            except (
                ProviderWorkspaceError,
                VisualAdminAccessError,
                VisualAdminExecutionError,
            ) as exc:
                failed_index = index
                results.append({
                    'index': index,
                    'applied': False,
                    'error_type': type(exc).__name__,
                    'outcome': 'unknown-or-failed-provider-owned',
                })
                break
            results.append({
                'index': index, 'applied': True, 'result': result,
            })
        return {
            'schema': 'cdeadmin.visual-admin.bulk-result.v1',
            'requested_count': len(plans),
            'attempted_count': len(results),
            'applied_count': sum(
                item['applied'] is True for item in results
            ),
            'complete': failed_index is None,
            'failed_index': failed_index,
            'atomicity': 'not-claimed',
            'automatic_retry': False,
            'results': results,
        }

    def read_visual_admin_rows(self, server, request):
        return self._surface_row_call(server, 'read_visual_admin_rows', request)

    def read_cancellable_surface_rows(self, server, request, execution):
        return self._surface_row_call(server, 'read_visual_admin_rows', request, execution=execution)

    def mutate_surface_rows(self, server, request):
        return self._surface_row_call(server, 'mutate_surface_rows', request)

    def _surface_row_call(self, server, method, request, *, execution=None):
        context, callback, payload = self._prepare_visual_admin_call(server, method, request)
        payload.pop('_row_read_execution', None)
        if context.provider_id == 'org.pgadmin.postgresql':
            target = payload.get('target_resource') or {}
            resource_id = target.get('resource_id')
            if not isinstance(resource_id, str) or not resource_id:
                raise ProviderWorkspaceError('A registered PostgreSQL relation is required')
            resource = self.resource_service.cache.resource(
                context, ResourceRef(context.endpoint_id, resource_id)
            )
            if not resource or resource.get('resource_kind') not in {
                'table', 'partitioned-table', 'partition', 'view', 'materialized-view', 'foreign-table',
            }:
                raise ProviderWorkspaceError('PostgreSQL relation is unavailable in the current catalog')
            payload['target_resource'] = resource
        if execution is not None and context.provider_id in {
            'org.pgadmin.postgresql', 'org.cdeadmin.firebird', 'org.cdeadmin.firebird.embedded',
            'org.cdeadmin.sqlite', 'org.cdeadmin.duckdb',
            'org.cdeadmin.mysql', 'org.cdeadmin.mariadb',
        }:
            payload['_row_read_execution'] = execution
        return callback(payload)

    def cancel_visual_admin_rows(self, server, request):
        return self._visual_admin_call(
            server, 'cancel_visual_admin_rows', request
        )

    def data_surface_action(self, server, request):
        if getattr(self, '_data_surface_host', None) is None:
            from .data_surface_host import DataSurfaceHostService
            self._data_surface_host = DataSurfaceHostService()
        try:
            return self._data_surface_host.dispatch(
                self, server, request if isinstance(request, dict) else {}
            )
        except (ValueError, RuntimeError) as exc:
            raise ProviderWorkspaceError(str(exc)) from exc

    def sql_surface_action(self, server, request):
        if getattr(self, '_sql_surface_host', None) is None:
            from .sql_surface_host import SqlSurfaceHostService
            self._sql_surface_host = SqlSurfaceHostService()
        try:
            return self._sql_surface_host.dispatch(
                self, server, request if isinstance(request, dict) else {}
            )
        except (ValueError, RuntimeError) as exc:
            raise ProviderWorkspaceError(str(exc)) from exc

    def visual_admin_operation_action(self, server, action, request):
        methods = {
            'visual_admin_operation_list': 'list_visual_admin_operations',
            'visual_admin_operation_get': 'get_visual_admin_operation',
            'visual_admin_operation_refresh': (
                'refresh_visual_admin_operation'
            ),
            'visual_admin_operation_cancel': 'cancel_visual_admin_operation',
            'visual_admin_operation_post_state': (
                'validate_visual_admin_post_state'
            ),
        }
        try:
            method = methods[action]
        except KeyError as exc:
            raise ProviderWorkspaceError(
                'visual administration operation action is unavailable'
            ) from exc
        context, callback, payload = self._prepare_visual_admin_call(
            server, method, request or {}
        )
        principal = self._operation_principal(server)
        if action == 'visual_admin_operation_list':
            live = callback(payload)
            live_items = live.get('items', [])
            for item in live_items:
                self._record_visual_admin_audit(server, context, item)
            durable = (
                self.operation_bus.list_provider_audit(
                    context.endpoint_id, principal
                ) if self.operation_bus is not None else []
            )
            merged = {
                item['operation_id']: {
                    **item, 'durable_audit': True,
                    'live_provider_handle_available': False,
                }
                for item in durable
            }
            merged.update({
                item['operation_id']: {
                    **item, 'durable_audit': self.operation_bus is not None,
                    'live_provider_handle_available': True,
                }
                for item in live_items
            })
            return {
                'schema': 'cdeadmin.visual-admin.operation-list.v1',
                'items': list(merged.values()),
                'restart_safe_audit': self.operation_bus is not None,
            }
        try:
            result = callback(payload)
        except VisualAdminExecutionError as exc:
            self._record_visual_admin_audit(server, context, exc.operation)
            if action in {
                    'visual_admin_operation_cancel',
                    'visual_admin_operation_post_state'}:
                self.resource_service.invalidate(context)
            raise
        except VisualAdminAccessError:
            if action != 'visual_admin_operation_get' or \
                    self.operation_bus is None:
                raise
            operation_id = (request or {}).get('operation_id')
            result = self.operation_bus.get_provider_audit(
                context.endpoint_id, principal, operation_id
            )
            return {
                **result,
                'durable_audit': True,
                'live_provider_handle_available': False,
                'restart_safe_audit': True,
            }
        if action in {
                'visual_admin_operation_cancel',
                'visual_admin_operation_post_state'}:
            self.resource_service.invalidate(context)
        if isinstance(result, dict) and result.get('operation_id'):
            self._record_visual_admin_audit(server, context, result)
            return {
                **result,
                'durable_audit': self.operation_bus is not None,
                'live_provider_handle_available': True,
                'restart_safe_audit': self.operation_bus is not None,
            }
        return result

    def _record_visual_admin_audit(self, server, context, operation):
        if self.operation_bus is None:
            return
        self.operation_bus.record_provider_audit(
            context.endpoint_id, self._operation_principal(server), operation
        )
        from . import activity_hooks
        activity_hooks.operation_audit(server, operation)

    def _operation_principal(self, server):
        return f'user:{self._principal_id(server)}'

    def _history_context(self, server, target, dialect):
        from .query_history import HistoryScope
        profile = getattr(getattr(server, 'endpoint_profile', None), 'profile_id', None)
        if profile not in {None, 'postgresql-native', 'firebird-native', 'firebird-embedded', 'mysql-native', 'mariadb-native', 'duckdb-native', 'sqlite-native'}:
            raise ProviderWorkspaceError('SQL history is not admitted for this engine')
        context, endpoint, _root = self.endpoint_service.workspace(server, database_target_id=target)
        if profile in {None, 'postgresql-native'}:
            from ..providers.postgresql.connection_target import database_oid
            try:
                oid = database_oid(target)
            except ValueError:
                raise ProviderWorkspaceError('Select an explicit native PostgreSQL database for history') from None
            if context.profile_id != 'postgresql-native' or oid is None or dialect is not None:
                raise ProviderWorkspaceError('PostgreSQL history requires its native database target and language')
            return HistoryScope(self._principal_id(server), server.id, target, 'postgresql-sql', engine='postgresql')
        if profile == 'duckdb-native':
            if context.profile_id != profile or dialect is not None:
                raise ProviderWorkspaceError('DuckDB history requires its native database target and language')
            targets = self.endpoint_service.database_catalog(server)['targets']
            matches = [item for item in targets if item['target_id'] == target]
            if (not isinstance(target, str) or not target or len(matches) != 1 or
                    not matches[0].get('database') or
                    matches[0]['database'] != endpoint['route'].get('database')):
                raise ProviderWorkspaceError('Select an explicit registered DuckDB file for history')
            return HistoryScope(self._principal_id(server), server.id, target, 'duckdb-sql', engine='duckdb')
        if profile == 'sqlite-native':
            if context.profile_id != profile or dialect is not None:
                raise ProviderWorkspaceError('SQLite history requires its native file target and language')
            targets = self.endpoint_service.database_catalog(server)['targets']
            matches = [item for item in targets if item['target_id'] == target]
            if (not isinstance(target, str) or not target or len(matches) != 1 or
                    not matches[0].get('database') or
                    matches[0]['database'] != endpoint['route'].get('database')):
                raise ProviderWorkspaceError('Select an explicit registered SQLite file for history')
            return HistoryScope(self._principal_id(server), server.id, target, 'sqlite-sql', engine='sqlite')
        if profile in {'mysql-native', 'mariadb-native'}:
            engine = 'mariadb' if profile == 'mariadb-native' else 'mysql'
            label = 'MariaDB' if engine == 'mariadb' else 'MySQL'
            if context.profile_id != profile or dialect is not None:
                raise ProviderWorkspaceError(f'{label} history requires its native database target and language')
            targets = self.endpoint_service.database_catalog(server)['targets']
            matches = [item for item in targets if item['target_id'] == target]
            if (not isinstance(target, str) or not target or len(matches) != 1 or
                    not matches[0].get('database') or
                    matches[0]['database'] != endpoint['route'].get('database')):
                raise ProviderWorkspaceError(f'Select an explicit registered {label} database for history')
            return HistoryScope(self._principal_id(server), server.id, target, engine + '-sql', engine=engine)
        if not isinstance(target, str) or not target:
            matches = [item['target_id'] for item in self.endpoint_service.database_catalog(server)['targets']
                       if item['database'] == endpoint['route']['database']]
            if len(matches) != 1:
                raise ProviderWorkspaceError('Select a registered database target for SQL history')
            target = matches[0]
        return HistoryScope(self._principal_id(server), server.id, target, 3 if dialect is None else dialect)

    def firebird_object_templates(self, server, request):
        from .firebird_templates import context as template_context, render
        if not isinstance(request, dict) or set(request) - {
                'resource_id', 'generation', 'database_target_id', 'template', 'new_name'}:
            raise ProviderWorkspaceError('Invalid object-template request')
        if getattr(getattr(server, 'endpoint_profile', None), 'profile_id', None) not in {
                'firebird-native', 'firebird-embedded'}:
            raise ProviderWorkspaceError('Native templates require Firebird')
        target = request.get('database_target_id')
        snapshot = self.navigator_snapshot(server, database_target_id=target)
        if request.get('generation') != snapshot['generation']:
            raise ProviderWorkspaceError('Catalog changed; refresh the object before rendering a template')
        try:
            result = template_context(snapshot, request.get('resource_id'))
            if 'template' in request:
                return render(result, request['template'], request.get('new_name'))
            return result
        except ValueError as error:
            raise ProviderWorkspaceError(str(error)) from error

    def firebird_isql_context(self, server, request):
        """Describe an owned TCP or same-host embedded target; never launch or export secrets."""
        import os
        from pathlib import Path
        import socket
        import sys
        from ..providers.firebird.connection_strings import database_dsn
        from ..sdk.relational import RelationalClientError
        if not isinstance(request, dict) or set(request) != {'database_target_id'}:
            raise ProviderWorkspaceError('Select one registered Firebird database')
        target = request['database_target_id']
        if not isinstance(target, str) or not target:
            raise ProviderWorkspaceError('Select one registered Firebird database')
        profile_id = getattr(getattr(server, 'endpoint_profile', None), 'profile_id', None)
        if profile_id not in {'firebird-native', 'firebird-embedded'}:
            raise ProviderWorkspaceError('Desktop ISQL requires a Firebird registration')
        context, endpoint, _root = self.endpoint_service.workspace(server, database_target_id=target)
        route = endpoint['route']
        dialect = route.get('sql_dialect', 3)
        if type(dialect) not in (int, str) or str(dialect) not in {'1', '3'}:
            raise ProviderWorkspaceError('Native client SQL dialect must be 1 or 3')
        if profile_id == 'firebird-embedded':
            if sys.platform != 'linux':
                raise ProviderWorkspaceError('Embedded desktop ISQL is qualified on Linux hosts only')
            from ..providers.firebird.local_services import admit_service_route, file_identity
            try:
                admitted = admit_service_route(route)
                identity = file_identity(admitted)
                fs_root = str(Path(admitted['filesystem_root']).resolve(strict=True))
                boot_id = Path('/proc/sys/kernel/random/boot_id').read_text(encoding='utf-8').strip()
            except (RelationalClientError, OSError, KeyError) as error:
                raise ProviderWorkspaceError(str(error)) from error
            if not boot_id:
                raise ProviderWorkspaceError('Application host boot identity is unavailable')
            registry = getattr(self.endpoint_service, 'provider_registry', None)
            if context is not None and registry is not None:
                try:
                    provider = registry.resolve(context).instance
                    release_idle = getattr(getattr(provider, 'client', None), '_release_idle_catalog', None)
                    if callable(release_idle):
                        release_idle(admitted)
                except Exception:
                    pass
            lock_env = os.environ.get('FIREBIRD_LOCK') or ''
            lock_dir = ''
            if lock_env:
                try:
                    resolved_lock = Path(lock_env).resolve(strict=True)
                    if resolved_lock.is_dir():
                        lock_dir = str(resolved_lock)
                except OSError:
                    lock_dir = ''
            return {
                'schema': 'scratchrobin.firebird.isql-context@1',
                'attachment_mode': 'embedded',
                'database_target_id': target,
                'database': identity['path'],
                'filesystem_root': fs_root,
                'same_host_authority': {
                    'platform': 'linux',
                    'boot_id': boot_id,
                    'hostname': socket.gethostname(),
                    'database_identity': {
                        'device': identity['device'],
                        'inode': identity['inode'],
                    },
                    'firebird_lock_directory': lock_dir,
                },
                'native_provider': 'Engine13',
                'password_required': False,
                'user': admitted.get('user') or 'SYSDBA',
                'role': admitted.get('role') or '',
                'charset': admitted.get('charset') or 'UTF8',
                'sql_dialect': int(dialect),
            }
        if not route.get('host') or route.get('protocol') == 'XNET':
            raise ProviderWorkspaceError('Desktop ISQL requires an explicit TCP host')
        return {'schema': 'scratchrobin.firebird.isql-context@1',
                'database_target_id': target,
                'dsn': database_dsn(route['database'], route['host'], route.get('port'), route.get('protocol') or 'INET'),
                'user': route.get('user') or '', 'role': route.get('role') or '',
                'charset': route.get('charset') or 'UTF8', 'sql_dialect': int(dialect)}

    def firebird_trace_action(self, server, request):
        from dataclasses import asdict
        from ..operations.store import JsonOperationStore
        from ..providers.firebird.provider import FirebirdProvider, _create_client
        from ..providers.firebird.trace_config import (
            normalize, normalize_service_options, observe_scope, text, descriptor,
            render, render_services, read_audit_log_tail,
        )
        from .firebird_schema_plan import digest
        from .firebird_trace_actions import TraceActions
        if (not isinstance(request, dict) or not isinstance(request.get('database_target_id'), str)
                or not request['database_target_id'] or not isinstance(request.get('action'), str)):
            raise ProviderWorkspaceError('Select a registered database and trace action')
        target = request['database_target_id']
        context, endpoint, _root = self.endpoint_service.workspace(server, database_target_id=target)
        provider = self.endpoint_service.provider_registry.resolve(context).instance
        if not isinstance(provider, FirebirdProvider):
            raise ProviderWorkspaceError('Native trace requires Firebird')
        provider._admit_transport({'route': endpoint['route']})
        provider._require('administer', 'resource')
        provider._require('maintenance_admin', 'endpoint')
        store = getattr(self.operation_bus, 'store', None)
        if not isinstance(store, JsonOperationStore):
            raise ProviderWorkspaceError('Native trace requires durable operation storage')
        journal = TraceActions(store.path.with_name('firebird-trace-operations.json'))
        owner = self._operation_principal(server)
        binding = digest({'context': asdict(context), 'route': endpoint['route'], 'target': target})
        action = request['action']
        body = {key: value for key, value in request.items() if key not in {'database_target_id', 'action'}}

        def temporary_service():
            temp_client = _create_client(
                provider.permissions,
                attachment_mode=endpoint['route'].get('attachment_mode') or 'network',
                profile=provider.profile,
                administration=provider.client.config.administration,
            )
            handle = temp_client._connect_server({'route': copy.deepcopy(endpoint['route'])})
            handle.spb = b''
            return temp_client, handle

        try:
            if action == 'describe' and not body:
                return descriptor()
            if action == 'list' and not body:
                return self.firebird_traces.listing(owner, binding)
            if action == 'list_native' and not body:
                temp_client, handle = temporary_service()
                try:
                    return self.firebird_traces.list_native_sessions(owner, binding, handle)
                finally:
                    temp_client.close()
            if action == 'read_audit_log' and not set(body) - {'log_filename', 'allowed_root', 'max_bytes', 'max_lines'}:
                from pathlib import Path
                from ..providers.firebird.lock_print import resolve_host_scope
                host_scope = resolve_host_scope(context.endpoint_id, endpoint['route'])
                default_root = str(Path(host_scope['database']).parent)
                allowed_root = body.get('allowed_root') or default_root
                allowed_path = Path(allowed_root).resolve(strict=True)
                runtime_root = Path(host_scope['runtime_root']).resolve(strict=True)
                db_root = Path(host_scope['database']).parent.resolve(strict=True)
                if (allowed_path != runtime_root and runtime_root not in allowed_path.parents
                        and allowed_path != db_root and db_root not in allowed_path.parents):
                    raise ValueError('Audit log root must lie within the admitted host runtime or database root')
                return read_audit_log_tail(
                    body.get('log_filename', ''),
                    str(allowed_path),
                    max_bytes=body.get('max_bytes', 65536),
                    max_lines=body.get('max_lines', 200),
                )
            if action == 'get' and set(body) == {'review_id'} and isinstance(body['review_id'], str):
                return journal.get(owner, binding, body['review_id'])
            if action == 'poll' and not set(body) - {'trace_id', 'after', 'limit'} and isinstance(body.get('trace_id'), str):
                try:
                    self.firebird_traces._get(owner, binding, body['trace_id'])
                except ValueError:
                    return journal.session(owner, binding, body['trace_id'])
                return self.firebird_traces.poll(owner, binding, body['trace_id'], body.get('after', 0), body.get('limit', 200))
            if action == 'review':
                operation = body.get('operation')
                if not isinstance(operation, str):
                    raise ValueError('Select a native trace operation')
                if operation == 'start' and not set(body) - {'operation', 'options', 'name'}:
                    options = normalize(body.get('options', {}))
                    name = text(body.get('name', 'ScratchBird Studio native trace'), 128)
                    scope = observe_scope(provider.client, endpoint['route'])
                    return journal.review(owner, binding, operation, {
                        'scope': scope,
                        'options': options,
                        'name': name,
                        'native_configuration': render(scope['database'], options, scope['attachment_names']),
                    })
                if operation == 'start_services' and not set(body) - {'operation', 'service_options', 'database_options', 'name'}:
                    svc_opts = normalize_service_options(body.get('service_options', {}))
                    db_opts = (
                        normalize(body['database_options'])
                        if body.get('database_options') is not None else None
                    )
                    name = text(body.get('name', 'ScratchBird Studio native service trace'), 128)
                    scope = observe_scope(provider.client, endpoint['route'])
                    rendered = render_services(
                        svc_opts,
                        database=scope['database'] if db_opts is not None else None,
                        database_options=db_opts,
                        attachment_names=scope['attachment_names'] if db_opts is not None else (),
                    )
                    return journal.review(owner, binding, operation, {
                        'scope': scope,
                        'service_options': svc_opts,
                        'database_options': db_opts,
                        'name': name,
                        'native_configuration': rendered,
                    })
                if operation in {'stop', 'suspend', 'resume', 'release', 'forget'} and set(body) == {'operation', 'trace_id'} and isinstance(body['trace_id'], str):
                    self.firebird_traces._get(owner, binding, body['trace_id'])
                    return journal.review(owner, binding, operation, {'trace_id': body['trace_id']})
                if (operation in {'suspend_external', 'resume_external', 'stop_external'}
                        and set(body) == {'operation', 'native_session_id'}
                        and type(body['native_session_id']) is int):
                    temp_client, handle = temporary_service()
                    try:
                        expected = self.firebird_traces.observe_external_target(
                            owner, binding, handle, body['native_session_id'],
                        )
                    finally:
                        temp_client.close()
                    return journal.review(owner, binding, operation, {'expected_target': expected})
                raise ValueError('Invalid trace review')
            if action == 'apply':
                def execute(record):
                    payload = record['payload']
                    op = record['operation']
                    if op in {'stop', 'suspend', 'resume', 'release', 'forget'}:
                        return self.firebird_traces.control(owner, binding, payload['trace_id'], op)
                    if op in {'suspend_external', 'resume_external', 'stop_external'}:
                        temp_client, handle = temporary_service()
                        try:
                            return self.firebird_traces.control_external(
                                owner, binding, handle, payload['expected_target'], op,
                            )
                        finally:
                            temp_client.close()
                    if op == 'start':
                        if render(payload['scope']['database'], payload['options'],
                                  payload['scope'].get('attachment_names', ())) != payload.get('native_configuration'):
                            return {'state': 'rejected', 'native_dispatched': False,
                                    'reason': 'Native trace configuration changed; review again'}
                    elif op == 'start_services':
                        db_opts = payload.get('database_options')
                        expected_cfg = render_services(
                            payload['service_options'],
                            database=payload['scope']['database'] if db_opts is not None else None,
                            database_options=db_opts,
                            attachment_names=payload['scope'].get('attachment_names', ()) if db_opts is not None else (),
                        )
                        if expected_cfg != payload.get('native_configuration'):
                            return {'state': 'rejected', 'native_dispatched': False,
                                    'reason': 'Native service trace configuration changed; review again'}
                    else:
                        return {'state': 'rejected', 'native_dispatched': False,
                                'reason': 'Unknown reviewed trace operation'}
                    try:
                        current_scope = observe_scope(provider.client, endpoint['route'])
                    except Exception as error:
                        return {'state': 'rejected', 'native_dispatched': False,
                                'error_type': type(error).__name__,
                                'reason': 'Cannot revalidate the reviewed database; review again'}
                    if current_scope != payload['scope']:
                        return {'state': 'rejected', 'native_dispatched': False,
                                'reason': 'Native database identity changed; review again'}
                    client = _create_client(
                        provider.permissions,
                        attachment_mode=endpoint['route'].get('attachment_mode') or 'network',
                        profile=provider.profile,
                        administration=provider.client.config.administration,
                    )

                    def connect():
                        handle = client._connect_server({'route': copy.deepcopy(endpoint['route'])})
                        # No reconnect: trace controls keep the native handle,
                        # not an authentication buffer containing credentials.
                        handle.spb = b''
                        return handle

                    def release():
                        client.close()
                        return not client._connections and not client._server_handles

                    if op == 'start':
                        result = self.firebird_traces.start(
                            owner, binding, payload['scope'], payload['options'],
                            payload['name'], connect, release,
                            lambda snapshot: journal.finish_session(owner, binding, snapshot),
                        )
                    else:
                        result = self.firebird_traces.start_services(
                            owner, binding, payload['scope'], payload['service_options'],
                            payload['name'], connect, release,
                            lambda snapshot: journal.finish_session(owner, binding, snapshot),
                            database_options=payload.get('database_options'),
                        )
                    journal.finish_session(owner, binding, result)
                    return result
                return journal.apply(owner, binding, body, execute)
            raise ValueError('Invalid trace action')
        except ValueError as error:
            raise ProviderWorkspaceError(str(error)) from None

    def firebird_lock_print_action(self, server, request):
        from dataclasses import asdict
        from pathlib import Path
        from ..operations.store import JsonOperationStore
        from ..providers.firebird.provider import FirebirdProvider
        from ..providers.firebird.lock_print import (
            descriptor, normalize_options, resolve_host_scope,
            read_plan, execute_lock_print,
        )
        from .firebird_schema_plan import digest
        from .firebird_lock_print_actions import LockPrintActions
        if (not isinstance(request, dict)
                or not isinstance(request.get('database_target_id'), str)
                or not request['database_target_id']
                or not isinstance(request.get('action'), str)):
            raise ProviderWorkspaceError('Select a registered database and lock-print action')
        target = request['database_target_id']
        context, endpoint, _root = self.endpoint_service.workspace(server, database_target_id=target)
        provider = self.endpoint_service.provider_registry.resolve(context).instance
        if not isinstance(provider, FirebirdProvider):
            raise ProviderWorkspaceError('Native fb_lock_print requires Firebird')
        provider._admit_transport({'route': endpoint['route']})
        provider._require('administer', 'resource')
        provider._require('maintenance_admin', 'endpoint')
        store = getattr(self.operation_bus, 'store', None)
        if not isinstance(store, JsonOperationStore):
            raise ProviderWorkspaceError('Native fb_lock_print requires durable operation storage')
        journal = LockPrintActions(store.path.with_name('firebird-lock-print-operations.json'))
        owner = self._operation_principal(server)
        binding = digest({'context': asdict(context), 'route': endpoint['route'], 'target': target})
        action = request['action']
        body = {k: v for k, v in request.items() if k not in {'database_target_id', 'action'}}
        try:
            if action == 'describe' and not body:
                return descriptor()
            if action == 'list' and not body:
                return journal.listing(owner, binding)
            if action == 'get' and set(body) == {'review_id'} and isinstance(body['review_id'], str):
                return journal.get(owner, binding, body['review_id'])
            if action == 'review' and set(body) <= {'options'}:
                scope = resolve_host_scope(context.endpoint_id, endpoint['route'])
                options = normalize_options(
                    body.get('options', {}),
                    database_name=Path(scope['database']).name,
                )
                return journal.review(owner, binding, {
                    'scope': scope,
                    'options': options,
                    'read_plan': read_plan(scope, options),
                })
            if action == 'apply':
                return journal.apply(
                    owner, binding, body,
                    lambda record: execute_lock_print(record['payload']['scope'], record['payload']['options']),
                )
            raise ValueError('Invalid fb_lock_print action')
        except ValueError as error:
            raise ProviderWorkspaceError(str(error)) from None

    def _firebird_host_context(self, server, request, label):
        from dataclasses import asdict
        from ..operations.store import JsonOperationStore
        from ..providers.firebird.provider import FirebirdProvider
        from .firebird_schema_plan import digest
        if not isinstance(request, dict) or not isinstance(request.get('action'), str):
            raise ProviderWorkspaceError(f'Select a {label} action')
        target = request.get('database_target_id')
        target_arg = target if isinstance(target, str) and target else Ellipsis
        context, endpoint, _root = self.endpoint_service.workspace(server, database_target_id=target_arg)
        provider = self.endpoint_service.provider_registry.resolve(context).instance
        if not isinstance(provider, FirebirdProvider):
            raise ProviderWorkspaceError(f'{label} requires a Firebird endpoint')
        provider._admit_transport({'route': endpoint['route']})
        provider._require('administer', 'resource')
        provider._require('maintenance_admin', 'endpoint')
        store = getattr(self.operation_bus, 'store', None)
        if not isinstance(store, JsonOperationStore):
            raise ProviderWorkspaceError(f'{label} requires durable operation storage')
        owner = self._operation_principal(server)
        binding = digest({
            'context': asdict(context),
            'endpoint_id': context.endpoint_id,
            'target': target if isinstance(target, str) else None,
        })
        body = {k: v for k, v in request.items() if k not in {'database_target_id', 'action'}}
        return context, endpoint, provider, store, owner, binding, request['action'], body

    def firebird_host_configuration_action(self, server, request):
        from ..providers.firebird.host_runtime_grant import resolve_admin_host_scope
        from ..providers.firebird.host_configuration import (
            descriptor, inspect_host_configuration,
            prepare_configuration_review, apply_host_configuration,
        )
        from .firebird_host_actions import HostActions
        context, endpoint, provider, store, owner, binding, action, body = (
            self._firebird_host_context(server, request, 'Firebird host configuration')
        )
        journal = HostActions(
            store.path.with_name('firebird-host-config-operations.json'),
            'firebird_host_config_actions',
            {'update_configuration'},
        )
        try:
            if action == 'describe' and not body:
                return descriptor()
            if action == 'list' and not body:
                return journal.listing(owner, binding)
            if action == 'get' and set(body) == {'review_id'} and isinstance(body['review_id'], str):
                return journal.get(owner, binding, body['review_id'])
            if action == 'inspect' and not body:
                scope = resolve_admin_host_scope(context.endpoint_id, endpoint['route'], require_mutation=False)
                return inspect_host_configuration(scope, provider.client, endpoint['route'])
            if action == 'review':
                scope = resolve_admin_host_scope(context.endpoint_id, endpoint['route'], require_mutation=True)
                reviewed = prepare_configuration_review(scope, body)
                return journal.review(owner, binding, 'update_configuration', reviewed)
            if action == 'apply':
                return journal.apply(owner, binding, body, apply_host_configuration)
            raise ValueError('Invalid Firebird host configuration action')
        except ValueError as error:
            raise ProviderWorkspaceError(str(error)) from None

    def firebird_plugin_deployment_action(self, server, request):
        from ..providers.firebird.host_runtime_grant import resolve_admin_host_scope
        from ..providers.firebird.plugin_deployment import (
            descriptor, inspect_plugin_environment,
            prepare_plugin_review, apply_plugin_operation,
        )
        from .firebird_host_actions import HostActions
        context, endpoint, provider, store, owner, binding, action, body = (
            self._firebird_host_context(server, request, 'Firebird plugin deployment')
        )
        journal = HostActions(
            store.path.with_name('firebird-plugin-operations.json'),
            'firebird_plugin_actions',
            {'deploy_udr_module', 'remove_udr_module', 'deploy_plugin', 'remove_plugin'},
        )
        try:
            if action == 'describe' and not body:
                return descriptor()
            if action == 'list' and not body:
                return journal.listing(owner, binding)
            if action == 'get' and set(body) == {'review_id'} and isinstance(body['review_id'], str):
                return journal.get(owner, binding, body['review_id'])
            if action == 'inspect' and not body:
                scope = resolve_admin_host_scope(context.endpoint_id, endpoint['route'], require_mutation=False)
                return inspect_plugin_environment(scope, provider.client, endpoint['route'])
            if action == 'review':
                scope = resolve_admin_host_scope(context.endpoint_id, endpoint['route'], require_mutation=True)
                reviewed = prepare_plugin_review(scope, body, provider.client, endpoint['route'])
                return journal.review(owner, binding, reviewed['operation'], reviewed)
            if action == 'apply':
                return journal.apply(owner, binding, body, apply_plugin_operation)
            raise ValueError('Invalid Firebird plugin deployment action')
        except ValueError as error:
            raise ProviderWorkspaceError(str(error)) from None

    def firebird_runtime_lifecycle_action(self, server, request):
        from ..providers.firebird.host_runtime_grant import resolve_admin_host_scope
        from ..providers.firebird.runtime_lifecycle import (
            descriptor, inspect_runtime_environment, inspect_database_ods,
            prepare_runtime_review, apply_runtime_operation,
        )
        from .firebird_host_actions import HostActions
        context, endpoint, _provider, store, owner, binding, action, body = (
            self._firebird_host_context(server, request, 'Firebird runtime lifecycle')
        )
        journal = HostActions(
            store.path.with_name('firebird-runtime-operations.json'),
            'firebird_runtime_actions',
            {'daemon_start', 'daemon_stop', 'daemon_restart', 'stage_runtime_bundle', 'migrate_database'},
        )
        try:
            if action == 'describe' and not body:
                return descriptor()
            if action == 'list' and not body:
                return journal.listing(owner, binding)
            if action == 'get' and set(body) == {'review_id'} and isinstance(body['review_id'], str):
                return journal.get(owner, binding, body['review_id'])
            if action == 'inspect' and not body:
                scope = resolve_admin_host_scope(context.endpoint_id, endpoint['route'], require_mutation=False)
                return inspect_runtime_environment(scope)
            if action == 'inspect_ods' and set(body) == {'database_path'} and isinstance(body['database_path'], str):
                scope = resolve_admin_host_scope(context.endpoint_id, endpoint['route'], require_mutation=False)
                return inspect_database_ods(scope, body['database_path'])
            if action == 'review':
                scope = resolve_admin_host_scope(context.endpoint_id, endpoint['route'], require_mutation=True)
                reviewed = prepare_runtime_review(scope, body)
                return journal.review(owner, binding, reviewed['operation'], reviewed)
            if action == 'apply':
                return journal.apply(owner, binding, body, apply_runtime_operation)
            raise ValueError('Invalid Firebird runtime lifecycle action')
        except ValueError as error:
            raise ProviderWorkspaceError(str(error)) from None

    def firebird_database_encryption_action(self, server, request):
        from ..providers.firebird.provider import FirebirdProvider
        from ..providers.firebird.host_runtime_grant import resolve_admin_host_scope
        from ..providers.firebird.database_encryption import (
            descriptor, inspect_encryption_status, wait_for_encryption_settle,
        )
        if not isinstance(request, dict) or not isinstance(request.get('action'), str):
            raise ProviderWorkspaceError('Invalid Firebird database encryption request')
        target = request.get('database_target_id')
        context, endpoint, _root = self.endpoint_service.workspace(
            server,
            database_target_id=target if isinstance(target, str) and target else Ellipsis,
        )
        provider = self.endpoint_service.provider_registry.resolve(context).instance
        if not isinstance(provider, FirebirdProvider):
            raise ProviderWorkspaceError('Firebird database encryption requires Firebird')
        provider._admit_transport({'route': endpoint['route']})
        provider._require('administer', 'resource')
        action = request['action']
        body = {k: v for k, v in request.items() if k not in {'database_target_id', 'action'}}
        try:
            if action == 'describe' and not body:
                return descriptor()
            try:
                host_scope = resolve_admin_host_scope(context.endpoint_id, endpoint['route'], require_mutation=False)
            except ValueError:
                host_scope = None
            if action == 'inspect' and not body:
                if not endpoint['route'].get('database'):
                    raise ValueError('Select a registered Firebird database target')
                return inspect_encryption_status(provider.client, endpoint['route'], host_scope=host_scope)
            if action == 'wait_settle' and set(body) <= {'expected_state_code', 'timeout_seconds'} and 'expected_state_code' in body:
                if not endpoint['route'].get('database'):
                    raise ValueError('Select a registered Firebird database target')
                return wait_for_encryption_settle(
                    provider.client,
                    endpoint['route'],
                    body['expected_state_code'],
                    timeout_seconds=body.get('timeout_seconds', 15),
                    host_scope=host_scope,
                )
            raise ValueError('Invalid Firebird database encryption action')
        except ValueError as error:
            raise ProviderWorkspaceError(str(error)) from None

    def firebird_replication_action(self, server, request):
        from ..providers.firebird.host_runtime_grant import resolve_admin_host_scope
        from ..providers.firebird.replication_workflow import (
            descriptor, inspect_replication_state,
            prepare_replication_review, apply_replication_operation,
        )
        from .firebird_host_actions import HostActions
        context, endpoint, provider, store, owner, binding, action, body = (
            self._firebird_host_context(server, request, 'Firebird replication workflow')
        )
        journal = HostActions(
            store.path.with_name('firebird-replication-operations.json'),
            'firebird_replication_actions',
            {'configure_primary', 'seed_replica', 'distribute_segments', 'promote_replica'},
        )
        try:
            if action == 'describe' and not body:
                return descriptor()
            if action == 'list' and not body:
                return journal.listing(owner, binding)
            if action == 'get' and set(body) == {'review_id'} and isinstance(body['review_id'], str):
                return journal.get(owner, binding, body['review_id'])
            if action == 'inspect' and not body:
                scope = resolve_admin_host_scope(context.endpoint_id, endpoint['route'], require_mutation=False)
                return inspect_replication_state(scope, provider.client, endpoint['route'])
            if action == 'review':
                scope = resolve_admin_host_scope(context.endpoint_id, endpoint['route'], require_mutation=True)
                reviewed = prepare_replication_review(scope, body, provider.client, endpoint['route'])
                return journal.review(owner, binding, reviewed['operation'], reviewed)
            if action == 'apply':
                return journal.apply(
                    owner,
                    binding,
                    body,
                    lambda rec: apply_replication_operation(rec, provider.client, endpoint['route']),
                )
            raise ValueError('Invalid Firebird replication workflow action')
        except ValueError as error:
            raise ProviderWorkspaceError(str(error)) from None

    def firebird_event_action(self, server, request):
        from ..providers.firebird.provider import FirebirdProvider
        from .firebird_schema_plan import digest
        from dataclasses import asdict
        if not isinstance(request, dict) or set(request) - {
                'action', 'database_target_id', 'names', 'subscription_id'}:
            raise ProviderWorkspaceError('Invalid native event request')
        target = request.get('database_target_id')
        if not isinstance(target, str) or not target:
            raise ProviderWorkspaceError('Select a registered database for events')
        context, endpoint, _root = self.endpoint_service.workspace(server, database_target_id=target)
        provider = self.endpoint_service.provider_registry.resolve(context).instance
        if not isinstance(provider, FirebirdProvider):
            raise ProviderWorkspaceError('Native event monitoring requires Firebird')
        provider._admit_transport({'route': endpoint['route']})
        owner = self._operation_principal(server)
        binding = digest({'context': asdict(context), 'route': endpoint['route'], 'target': target})
        action = request.get('action')
        try:
            if action == 'start':
                if set(request) != {'action', 'database_target_id', 'names'}:
                    raise ValueError('Invalid event start request')
                route = copy.deepcopy(endpoint['route'])
                native_session = {}
                def connect():
                    opened = provider.open_session({'route': route})
                    native_session['id'] = opened['session_id']
                    return provider._sessions[opened['session_id']].handle
                def close(_handle):
                    provider.close_session({'session_id': native_session['id']})
                return self.firebird_events.start(owner, binding, request['names'], connect, close)
            if action in {'poll', 'stop'}:
                if set(request) != {'action', 'database_target_id', 'subscription_id'} or not isinstance(request['subscription_id'], str):
                    raise ValueError('Invalid event subscription request')
                return self.firebird_events.action(owner, binding, request['subscription_id'], stop=action == 'stop')
            raise ValueError('Unknown native event action')
        except ValueError as error:
            raise ProviderWorkspaceError(str(error)) from error

    def metadata_search(self, server, request):
        from .metadata_search import validate, search
        try:
            target, query, fields, kind = validate(request)
        except ValueError as error:
            raise ProviderWorkspaceError(str(error)) from error
        registered = [item['target_id'] for item in self.endpoint_service.database_catalog(server)['targets']]
        # A server with no registered database has one scope: the server itself.
        if target not in (registered or ['cdeadmin-server-scope']):
            raise ProviderWorkspaceError('Database registration is unavailable')
        snapshot = self.navigator_snapshot(server, database_target_id=target)
        profile = getattr(getattr(server, 'endpoint_profile', None), 'profile_id', None)
        engine = profile.split('-')[0] if profile else None
        return {'target_id': target, **search(snapshot, query, fields, kind, engine=engine)}

    def firebird_editor_metadata(self, server, database_target_id):
        if getattr(getattr(server, 'endpoint_profile', None), 'profile_id', None) not in {
                'firebird-native', 'firebird-embedded'}:
            raise ProviderWorkspaceError('Firebird editor metadata requires a Firebird endpoint')
        snapshot = self.navigator_snapshot(server, database_target_id=database_target_id)
        from .firebird_editor import metadata
        return metadata(snapshot)

    def query_history_action(self, server, action, request):
        from .query_history import HistoryError
        factory = getattr(self, 'query_history_factory', None)
        if factory is None:
            raise ProviderWorkspaceError('SQL history persistence is unavailable')
        if not isinstance(request, dict) or set(request) - {
                'database_target_id', 'client_sql_dialect', 'search', 'policy', 'confirmed', 'entry_id'}:
            raise ProviderWorkspaceError('Invalid SQL history request')
        scope = self._history_context(server, request.get('database_target_id'), request.get('client_sql_dialect'))
        try:
            history = factory()
            if action == 'query_history_read':
                return history.read(scope, request.get('search', ''))
            if action == 'query_history_configure':
                return {'policy': history.configure(scope, request.get('policy'))}
            if action == 'query_history_clear' and request.get('confirmed') is True:
                return history.clear(scope)
            if action == 'query_history_remove' and isinstance(request.get('entry_id'), str):
                return {'removed': history.remove(scope, request['entry_id'])}
            raise HistoryError('Unknown SQL history action or missing clear confirmation')
        except HistoryError as error:
            raise ProviderWorkspaceError(str(error)) from None

    def query_history_finish(self, server, target, dialect, entry_id, **fields):
        """The editor reports how a recorded request ended (outcome, time, rows). Quietly does nothing when history is off or
        unavailable: a missing outcome must never fail the statement."""
        factory = getattr(self, 'query_history_factory', None)
        if factory is None or not isinstance(entry_id, str):
            return False
        try:
            return factory().finish(self._history_context(server, target, dialect), entry_id, **fields)
        except Exception:
            return False

    def _record_query_request(self, server, target, dialect, source, sensitive, kind, execute):
        """Hand a statement to the workspace, record it in the SQL history when that is on, and note in the user's activity journal that
        a statement was requested (its category, never its text; an accepted request has no outcome yet)."""
        from . import activity_hooks
        started = time.monotonic()
        try:
            result = self._record_history_request(server, target, dialect, source, sensitive, kind, execute)
        except Exception:
            activity_hooks.query_request(server, target, source, 'failed', duration_ms=int((time.monotonic() - started) * 1000))
            raise
        activity_hooks.query_request(server, target, source, 'unknown', duration_ms=int((time.monotonic() - started) * 1000),
                                     occurrence_id=result.get('occurrence_id') if isinstance(result, dict) else None)
        return result

    def _record_history_request(self, server, target, dialect, source, sensitive, kind, execute):
        factory = getattr(self, 'query_history_factory', None)
        admitted = getattr(getattr(server, 'endpoint_profile', None), 'profile_id', None) in {
            None, 'postgresql-native', 'firebird-native', 'firebird-embedded', 'mysql-native', 'mariadb-native', 'duckdb-native', 'sqlite-native'}
        if factory is None or not admitted:
            return execute()
        history = scope = entry = None
        notice = None
        try:
            scope = self._history_context(server, target, dialect)
            history = factory()
            entry = history.record(scope, source, sensitive=sensitive, kind=kind)
        except Exception as error:
            notice = 'SQL history recording unavailable (' + type(error).__name__ + ')'
        try:
            result = execute()
        except Exception:
            if entry and entry.get('recorded'):
                try:
                    history.observation(scope, entry['entry_id'], 'request-error')
                except Exception:
                    pass  # Preserve the original native request error.
            raise
        if entry and entry.get('recorded'):
            try:
                state = 'accepted'
                if kind == 'script-prepared':
                    state = 'preparation-rejected' if result.get('state') == 'invalid' else 'prepared'
                history.observation(scope, entry['entry_id'], state)
            except Exception as error:
                notice = 'SQL history observation unavailable (' + type(error).__name__ + ')'
        if isinstance(result, dict):
            result = {**result, 'sql_history': {**(entry or {}), 'warning': notice}}
        return result

    def _resolve_session_target_id(self, session_id, database_target_id):
        if database_target_id not in (None, Ellipsis):
            return database_target_id
        lookup = getattr(self.studio_service, 'session_database_target_id', None)
        if callable(lookup) and isinstance(session_id, str) and session_id:
            retained = lookup(session_id)
            if isinstance(retained, str) and retained:
                return retained
        return database_target_id

    def _resolve_occurrence_target_id(self, occurrence_id, database_target_id):
        if database_target_id not in (None, Ellipsis):
            return database_target_id
        lookup = getattr(self.studio_service, 'occurrence_database_target_id', None)
        if callable(lookup) and isinstance(occurrence_id, str) and occurrence_id:
            retained = lookup(occurrence_id)
            if isinstance(retained, str) and retained:
                return retained
        return database_target_id

    def open_session(
        self, server, language_profile, database_target_id=None, *, session_purpose=None,
    ):
        context, endpoint, _root = self.endpoint_service.workspace(
            server, database_target_id=database_target_id
        )
        if session_purpose is not None:
            if (session_purpose not in {'firebird-test-data', 'firebird-data-export', 'firebird-data-import', 'firebird-row-grid'} or
                    context.profile_id not in {'firebird-native', 'firebird-embedded'} or
                    language_profile != 'firebird-sql'):
                raise ProviderWorkspaceError('Session purpose is not admitted for this engine')
            endpoint = {**endpoint, 'route': {**endpoint['route'],
                'transaction_isolation': 'SNAPSHOT',
                'transaction_access': 'READ' if session_purpose == 'firebird-data-export' else 'WRITE',
                'transaction_lock_timeout': 10, 'transaction_auto_commit': False,
                'transaction_no_auto_undo': False, 'transaction_ignore_limbo': False}}
        if isinstance(database_target_id, str) and database_target_id and (
            isinstance(endpoint.get('route'), dict) and
            'database_target_id' not in endpoint['route']
        ):
            endpoint = {
                **endpoint,
                'route': {
                    **endpoint['route'],
                    'database_target_id': database_target_id,
                },
            }
        opened = self.studio_service.open_session(
            context, endpoint, language_profile
        )
        return {
            **opened,
            'session_id': opened['provider_session']['session_id'],
        }

    def execute(
        self, server, session_id, source, parameters=None,
        database_target_id=Ellipsis, *, max_rows=None, client_sql_dialect=None,
        script_mode=False, plan_mode=False, history_sensitive=False, profile_mode=False, statistics_mode=False,
        mysql_query_attributes=None,
    ):
        database_target_id = self._resolve_session_target_id(
            session_id, database_target_id
        )
        context, _endpoint, _root = self.endpoint_service.workspace(
            server, database_target_id=database_target_id
        )
        if type(history_sensitive) is not bool:
            raise ProviderWorkspaceError('History sensitive flag must be boolean')
        if not isinstance(source, str) or not source.strip():
            raise ProviderWorkspaceError('query source must not be empty')
        if parameters is not None and not isinstance(parameters, (dict, list)):
            raise ProviderWorkspaceError(
                'query parameters must be an object or array')
        policy = {'redact_keys': []}
        if mysql_query_attributes is not None:
            if context.provider_id!='org.cdeadmin.mysql':
                raise ProviderWorkspaceError('Query attributes are only admitted for native MySQL')
            from ..providers.mysql_family.mysql_query_attributes import request_value
            try:policy['mysql_query_attributes']=request_value(mysql_query_attributes)
            except ValueError as error:raise ProviderWorkspaceError(str(error)) from None
        if context.provider_id in {'org.cdeadmin.firebird', 'org.cdeadmin.firebird.embedded'} and not script_mode and not plan_mode:
            policy['firebird_statement_metrics'] = True
        if type(profile_mode) is not bool or profile_mode and (script_mode or plan_mode or context.provider_id not in {
                'org.cdeadmin.firebird', 'org.cdeadmin.firebird.embedded'}):
            raise ProviderWorkspaceError('Native profiling requires one Firebird statement')
        if profile_mode:
            policy['firebird_profile'] = True
        if type(statistics_mode) is not bool or statistics_mode and (script_mode or plan_mode or context.provider_id not in {
                'org.cdeadmin.firebird', 'org.cdeadmin.firebird.embedded'}):
            raise ProviderWorkspaceError('Query statistics require one Firebird statement')
        if statistics_mode:
            policy['firebird_statistics'] = True
        if type(script_mode) is not bool:
            raise ProviderWorkspaceError('script mode must be boolean')
        if script_mode:
            if context.provider_id not in {
                    'org.cdeadmin.firebird', 'org.cdeadmin.firebird.embedded'}:
                raise ProviderWorkspaceError(
                    'Provider has not admitted SQL scripts')
            policy['firebird_script'] = True
        if type(plan_mode) is not bool:
            raise ProviderWorkspaceError('plan mode must be boolean')
        if plan_mode:
            if (script_mode or context.provider_id not in {
                    'org.cdeadmin.firebird', 'org.cdeadmin.firebird.embedded',
                    'org.pgadmin.postgresql'}):
                raise ProviderWorkspaceError(
                    'Provider has not admitted single-statement plans')
            policy['postgresql_plan' if context.provider_id ==
                   'org.pgadmin.postgresql' else 'firebird_plan'] = True
        if client_sql_dialect is not None:
            if context.provider_id not in {
                    'org.cdeadmin.firebird', 'org.cdeadmin.firebird.embedded'}:
                raise ProviderWorkspaceError(
                    'client SQL dialect selection is only admitted for '
                    'Firebird')
            if (type(client_sql_dialect) is not int or
                    client_sql_dialect not in (1, 2, 3)):
                raise ProviderWorkspaceError(
                    'Firebird client SQL dialect must be integer 1, 2 or 3')
            policy['client_sql_dialect'] = client_sql_dialect
        if max_rows is not None:
            if context.provider_id not in {
                    'org.cdeadmin.firebird', 'org.cdeadmin.firebird.embedded'}:
                raise ProviderWorkspaceError(
                    'this provider has not admitted a maximum-row fetch '
                    'policy')
            if type(max_rows) is not int or not 1 <= max_rows <= 1_000_000:
                raise ProviderWorkspaceError(
                    'maximum fetched rows must be an integer from 1 to '
                    '1000000')
            policy['max_rows'] = max_rows
        def execute():
            return self.studio_service.execute(context, session_id, source,
                parameters=copy.deepcopy(parameters), output_policy=policy)
        if plan_mode:
            return execute()
        return self._record_query_request(server, database_target_id, client_sql_dialect,
            source, history_sensitive, 'script' if script_mode else 'statement', execute)

    def language_tool_action(self, server, action, data):
        if action == 'duckdb_editor_operation':
            from .duckdb_editor_operations import serve
            try:
                return serve(self, server, data)
            except (ValueError, KeyError, TypeError) as error:
                raise ProviderWorkspaceError(str(error)) from None
        if action == 'sqlite_editor_operation':
            from .sqlite_editor_operations import serve
            try:
                return serve(self, server, data)
            except (ValueError, KeyError, TypeError) as error:
                raise ProviderWorkspaceError(str(error)) from None
        if action in {'sqlite_retained_schema','sqlite_retained_schema_receipts'}:
            from .sqlite_retained_service import serve
            try:return serve(self,server,action,data)
            except (ValueError,KeyError,TypeError) as error:raise ProviderWorkspaceError(str(error)) from None
        if action in {'duckdb_retained_schema','duckdb_retained_schema_receipts'}:
            from .duckdb_retained_service import serve
            try:
                return serve(self, server, action, data)
            except (ValueError, KeyError, TypeError) as error:
                raise ProviderWorkspaceError(str(error)) from None
        if action in {'firebird_eds_pool','firebird_eds_pool_receipts'}:
            from .firebird_eds_pool_receipts import for_workspace
            if not isinstance(data.get('request'),dict):raise ProviderWorkspaceError('Select a native Firebird EDS request')
            try:
                archive=for_workspace(self,server,data.get('database_target_id'))
                request=data['request']
                if action=='firebird_eds_pool_receipts':
                    if set(request)=={'operation','review_id'} and request['operation']=='receipt':return {**archive.get(request['review_id']),'archived_read_only':True}
                    if set(request)=={'operation','review_id','review_digest','confirmed'} and request['operation']=='remove':
                        admitted=self.endpoint_service.provider_registry.admitted_permissions(self.endpoint_service._context(server.endpoint_profile,()))
                        if 'administer' not in admitted:raise ValueError('Native EDS receipt removal permission is unavailable')
                        return archive.remove(request['review_id'],request['review_digest'],request['confirmed'])
                    if request.get('operation')=='list' and not set(request)-{'operation','offset','limit'}:
                        return archive.recent(request.get('offset',0),request.get('limit',25))
                    raise ValueError('Select a read-only native EDS receipt request')
            except ValueError as error:raise ProviderWorkspaceError(str(error)) from None
        _resolver = getattr(self, '_resolve_session_target_id', None)
        resolved_tool_target = (
            _resolver(data.get('session_id'), data.get('database_target_id'))
            if callable(_resolver) else data.get('database_target_id')
        )
        context, endpoint, _root = self.endpoint_service.workspace(
            server, database_target_id=resolved_tool_target)
        from pgadmin.cdeadmin.data_studio.language_tools import LanguageToolError
        try:
            if action=='firebird_eds_pool':
                return self.studio_service.firebird_eds_pool_action(context,data.get('session_id'),data['request'],archive)
            if action in {'duckdb_session_receipts','duckdb_database_copy','duckdb_extensions','duckdb_attachments'}:
                from .duckdb_session_receipts import for_workspace,action as archived_action
                if not isinstance(data.get('request'),dict):
                    raise ProviderWorkspaceError('Select a native DuckDB operation request')
                try:archive=for_workspace(self,server,context,data.get('database_target_id'))
                except ValueError as error:raise ProviderWorkspaceError(str(error)) from None
                if action=='duckdb_session_receipts':
                    admitted=self.endpoint_service.provider_registry.admitted_permissions(context)
                    if not {'execute','data_read'}<=set(admitted):
                        raise ProviderWorkspaceError('Native DuckDB receipt access is unavailable')
                    try:return archived_action(archive,data['request'])
                    except ValueError as error:raise ProviderWorkspaceError(str(error)) from None
                self.studio_service.bind_duckdb_receipt_archive(context,data.get('session_id'),archive,endpoint['route'])
            if action == 'mariadb_backup_stages':
                if (not isinstance(data.get('request'), dict) or
                        not isinstance(data.get('database_target_id'), str) or not data['database_target_id']):
                    raise ProviderWorkspaceError('Select a native MariaDB backup-stage request')
                return self.studio_service.mariadb_backup_stage_action(context, data.get('session_id'), data['request'])
            if action == 'duckdb_database_copy':
                if (not isinstance(data.get('request'), dict) or
                        not isinstance(data.get('database_target_id'), str) or not data['database_target_id']):
                    raise ProviderWorkspaceError('Select a native DuckDB database-copy request')
                return self.studio_service.duckdb_database_copy_action(context, data.get('session_id'),
                    data['request'], endpoint['route'])
            if action=='duckdb_extensions':
                if not isinstance(data.get('request'),dict) or not isinstance(data.get('database_target_id'),str) or not data['database_target_id']:
                    raise ProviderWorkspaceError('Select a native DuckDB extension request')
                return self.studio_service.duckdb_extension_action(context,data.get('session_id'),data['request'],endpoint['route'])
            if action == 'duckdb_attachments':
                if (not isinstance(data.get('request'), dict) or
                        not isinstance(data.get('database_target_id'), str) or not data['database_target_id']):
                    raise ProviderWorkspaceError('Select a native DuckDB attachment request')
                result = self.studio_service.duckdb_attachment_action(context, data.get('session_id'),
                    data['request'], endpoint['route'])
                from .duckdb_alias_bindings import record_binding_notice
                return record_binding_notice(self, context, data['database_target_id'], result)
            if action == 'duckdb_runtime_settings':
                if not isinstance(data.get('request'), dict):
                    raise ProviderWorkspaceError('Select a typed DuckDB runtime-settings request')
                return self.studio_service.duckdb_runtime_settings_action(
                    context, data.get('session_id'), data['request'], endpoint['route'],
                )
            if action=='sqlite_native_preupdate':
                if not isinstance(data.get('request'),dict):raise ProviderWorkspaceError('Select a native SQLite preupdate request')
                return self.studio_service.sqlite_native_preupdate_action(context,data.get('session_id'),data['request'])
            if action == 'sqlite_connection_settings':
                if not isinstance(data.get('request'), dict):
                    raise ProviderWorkspaceError('Select a typed original-connection setting')
                return self.studio_service.sqlite_connection_settings_action(
                    context, data.get('session_id'), data['request'])
            if action == 'sqlite_connection_maintenance':
                if not isinstance(data.get('request'), dict):
                    raise ProviderWorkspaceError('Select a typed original-connection setting')
                return self.studio_service.sqlite_connection_maintenance_review(
                    context, data.get('session_id'), data['request'])
            if action == 'sqlite_connection_pragmas':
                if not isinstance(data.get('request'), dict):
                    raise ProviderWorkspaceError('Select a typed original-connection setting')
                host_authorized=False;host_principal=None
                if data['request'].get('pragma') in ('temp_store_directory','data_store_directory'):
                    from flask import has_request_context
                    if has_request_context():
                        import config
                        from flask_security import current_user
                        host_authorized=bool(current_user.is_authenticated and (
                            not config.SERVER_MODE or current_user.has_role('Administrator')))
                        if host_authorized:host_principal=str(current_user.id)
                return self.studio_service.sqlite_connection_pragmas_action(
                    context, data.get('session_id'), data['request'],host_authorized=host_authorized,host_principal=host_principal)
            if action == 'mariadb_editor_context':
                if not isinstance(data.get('request'), dict):
                    raise ProviderWorkspaceError('Select a typed original-session editor context')
                return self.studio_service.mariadb_editor_context_action(
                    context, data.get('session_id'), data['request'])
            if action == 'mariadb_session_flagsets':
                if not isinstance(data.get('request'), dict):
                    raise ProviderWorkspaceError('Select a typed original-session FLAGSET')
                return self.studio_service.mariadb_session_flagsets_action(
                    context, data.get('session_id'), data['request'])
            if action == 'mariadb_session_variables':
                if not isinstance(data.get('request'), dict):
                    raise ProviderWorkspaceError('Select a typed original-session system variable')
                return self.studio_service.mariadb_session_variables_action(
                    context, data.get('session_id'), data['request'])
            if action == 'sqlite_connection_config':
                if not isinstance(data.get('request'), dict):
                    raise ProviderWorkspaceError('Select a typed original-connection configuration')
                return self.studio_service.sqlite_connection_config_action(
                    context, data.get('session_id'), data['request'])
            if action == 'sqlite_connection_limits':
                if not isinstance(data.get('request'), dict):
                    raise ProviderWorkspaceError('Select a typed original-connection limit')
                return self.studio_service.sqlite_connection_limits_action(
                    context, data.get('session_id'), data['request'])
            if action=='sqlite_native_arrays':
                if not isinstance(data.get('request'),dict):raise ProviderWorkspaceError('Select a native SQLite array request')
                return self.studio_service.sqlite_native_array_action(context,data.get('session_id'),data['request'])
            if action=='sqlite_native_sessions':
                if not isinstance(data.get('request'),dict):raise ProviderWorkspaceError('Select a native SQLite capture request')
                return self.studio_service.sqlite_native_session_action(context,data.get('session_id'),data['request'])
            if action == 'sqlite_extensions':
                if not isinstance(data.get('request'), dict):
                    raise ProviderWorkspaceError('Invalid native extension request')
                return self.studio_service.sqlite_extension_action(context, data.get('session_id'), data['request'])
            if action == 'source_catalog':
                return self.studio_service.session_catalog(context, data.get('session_id'),
                    include_system=data.get('include_system', False))
            if action == 'session_notifications':
                return self.studio_service.session_notifications(
                    context, data.get('session_id'), data.get('notification_action'),
                    {'after_sequence': data.get('after_sequence', 0)})
            if action == 'source_format_context':
                source = data.get('source')
                if not isinstance(source, str) or len(source.encode('utf8')) > 1024 * 1024:
                    raise ProviderWorkspaceError('Formatting context requires bounded SQL source')
                return {'context': self.studio_service.formatting_context(
                    context, data.get('session_id'), source,
                    client_sql_dialect=data.get('client_sql_dialect'),
                )}
            if action == 'source_complete':
                source, prefix = data.get('source'), data.get('source_before_cursor')
                if (not isinstance(source, str) or not isinstance(prefix, str) or
                        len(source.encode('utf8')) > 1024 * 1024 or not source.startswith(prefix)):
                    raise ProviderWorkspaceError('Completion requires bounded source and its exact cursor prefix')
                options = {'client_sql_dialect': data['client_sql_dialect']} if 'client_sql_dialect' in data else {}
                return self.studio_service.complete(context, data.get('session_id'), source, prefix, **options)
            if action == 'source_validate':
                options = {'client_sql_dialect': data['client_sql_dialect']} if 'client_sql_dialect' in data else {}
                if 'script' in data:
                    options['script'] = data['script']
                if 'target_server_version' in data:
                    options['target_server_version'] = data['target_server_version']
                return self.studio_service.validate_source(context, data.get('session_id'), data.get('source'), **options)
            if action == 'native_script_prepare':
                parameters = data.get('parameters', {})
                if not isinstance(parameters, (dict, list)) or parameters:
                    raise ProviderWorkspaceError('Retained scripts require empty parameter bindings')
                return self._record_query_request(server, data.get('database_target_id'), data.get('client_sql_dialect'),
                    data.get('source'), data.get('history_sensitive', False), 'script-prepared',
                    lambda: self.studio_service.scripts.prepare(context, data.get('session_id'), data.get('source'),
                        **({'mysql_query_attributes':data['mysql_query_attributes']} if 'mysql_query_attributes' in data else {})))
            if action == 'native_script_advance':
                return self.studio_service.scripts.advance(context, data.get('plan_id'), data.get('revision'))
            if action == 'native_script_stop':
                return self.studio_service.scripts.stop(context, data.get('plan_id'))
            if action == 'native_script_discard':
                return self.studio_service.scripts.discard(context, data.get('plan_id'))
        except LanguageToolError as exc:
            raise ProviderWorkspaceError(str(exc)) from exc
        raise ProviderWorkspaceError('Unknown language-tool action')

    def preview_script(self, server, session_id, source,
                       database_target_id=Ellipsis):
        database_target_id = self._resolve_session_target_id(
            session_id, database_target_id
        )
        context, _endpoint, _root = self.endpoint_service.workspace(
            server, database_target_id=database_target_id)
        return self.studio_service.preview_script(context, session_id, source)

    def query_stream(self, server, session_id, request,
                     database_target_id=Ellipsis):
        database_target_id = self._resolve_session_target_id(
            session_id, database_target_id
        )
        context, _endpoint, _root = self.endpoint_service.workspace(
            server, database_target_id=database_target_id)
        if not isinstance(request, dict):
            raise ProviderWorkspaceError('Streaming request must be an object')
        try:
            return self.studio_service.query_stream(
                context, session_id, request)
        except Exception as exc:
            # Native messages may include SQL, paths, or credentials.
            from ..sdk.relational import RelationalClientError
            detail = (str(exc) if isinstance(exc, RelationalClientError)
                      else type(exc).__name__)
            raise ProviderWorkspaceError(
                'Stream request failed (' + detail +
                '). Close the stream before retrying; no rollback or '
                'commit is implied.') from None

    def poll(self, server, occurrence_id, database_target_id=Ellipsis, *, buffer_rows=None):
        if buffer_rows is not None and (type(buffer_rows) is not int or not 1 <= buffer_rows <= 500):
            raise ProviderWorkspaceError('Result buffer rows must be an integer from 1 to 500')
        database_target_id = self._resolve_occurrence_target_id(
            occurrence_id, database_target_id
        )
        context, _endpoint, _root = self.endpoint_service.workspace(
            server, database_target_id=database_target_id
        )
        occurrence = self.studio_service.poll(context, occurrence_id)
        from . import activity_hooks
        activity_hooks.query_finished(occurrence)
        response = {'occurrence': occurrence, 'rendered_result': None}
        result = occurrence.get('result')
        pending_firebird = (
            result is not None and result.get('complete') is False and
            result.get('extensions', {}).get('firebird', {}).get(
                'payload', {}).get('execution_state') == 'running'
        )
        # An asynchronous status observation is not a new result set. Do not
        # allocate/store/render an empty descriptor on every native poll.
        if result is not None and not pending_firebird:
            binding = self.endpoint_service.provider_registry.resolve(context)
            renderer = binding.instance.select_renderer(
                copy.deepcopy(result)
            )
            capabilities = renderer.get('capability_ids', ())
            descriptor = self.studio_service.admit_result(
                context, occurrence_id, capabilities
            )
            response['rendered_result'] = self.result_service.render(
                descriptor['result_id'], page_size=min(buffer_rows or 500,
                    descriptor.get('limits', {}).get('max_page_size', 500)),
                endpoint_id=context.endpoint_id,
            )
            with self._semantic_lock:
                semantic = self._semantic_executions.get(occurrence_id)
            if semantic is not None:
                if semantic['endpoint_id'] != context.endpoint_id:
                    raise ProviderWorkspaceError(
                        'semantic execution belongs to another endpoint'
                    )
                rendered = response['rendered_result']
                view = rendered.get('view_model') or {}
                records = view.get('rows', view.get('records', []))
                rendered['renderer_id'] = 'cdeadmin.result.cellset.pivot'
                rendered['component_reference'] = (
                    'cdeadmin/results/CubePivotView'
                )
                rendered['view_model'] = self.semantic_model_service.cellset(
                    semantic['model'], semantic['query'], records
                )
                rendered['reproducibility'] = {
                    **copy.deepcopy(semantic['reproducibility']),
                    'rendered_page_digest': hashlib.sha256(json.dumps(
                        rendered['view_model'], sort_keys=True,
                        separators=(',', ':'), ensure_ascii=False,
                        default=repr,
                    ).encode('utf-8')).hexdigest(),
                    'provider_snapshot': None,
                    'exact_data_replay_requires_provider_snapshot': True,
                    'common_layer_infers_snapshot_or_finality': False,
                }
        if buffer_rows is not None and response['rendered_result'] is not None:
            # Keep the original admitted result on the server. Do not duplicate
            # its native row arrays alongside the bounded browser page.
            response['occurrence'] = copy.deepcopy(occurrence)
            native_result = response['occurrence'].get('result') or {}
            fields = {'rows', 'records', 'entries', 'documents', 'points', 'graphs', 'matches', 'hits'}
            profile = getattr(binding.instance, 'profile', None)
            record_field = getattr(profile, 'result_records_field', None)
            if record_field:
                fields.add(record_field)
            page = response['rendered_result']['page']
            count = min(page['page_size'], max(0, page['sampled_count'] - page['offset']))
            for extension in (native_result.get('extensions') or {}).values():
                if not isinstance(extension, dict):
                    continue
                payload = extension.get('payload')
                if isinstance(payload, dict):
                    for field in fields:
                        if isinstance(payload.get(field), list):
                            payload.pop(field)
                    payload['buffered_row_count'] = count
                elif isinstance(payload, list):
                    extension['payload'] = []
            response['buffered_rows_only'] = True
        return response

    def result_page(self, server, request):
        """Render one endpoint-bound local result page."""
        if not isinstance(request, dict) or set(request).difference({
                'result_id', 'cursor', 'page_size'}):
            raise ProviderWorkspaceError('result page request is invalid')
        result_id = request.get('result_id')
        cursor = request.get('cursor')
        page_size = request.get('page_size', 500)
        if not isinstance(result_id, str) or not result_id:
            raise ProviderWorkspaceError('result ID is required')
        if cursor is not None and not isinstance(cursor, str):
            raise ProviderWorkspaceError('result cursor must be text')
        if isinstance(page_size, bool) or not isinstance(page_size, int):
            raise ProviderWorkspaceError('result page size must be an integer')
        context, _endpoint, _root = self.endpoint_service.workspace(server)
        return self.result_service.render(
            result_id, page_size=page_size, cursor=cursor,
            endpoint_id=context.endpoint_id,
        )

    def export_result(self, server, request):
        """Return one bounded, redacted result export for browser download."""
        if not isinstance(request, dict) or set(request) != {
                'result_id', 'format'}:
            raise ProviderWorkspaceError('result export request is invalid')
        result_id = request.get('result_id')
        export_format = request.get('format')
        if not isinstance(result_id, str) or not result_id:
            raise ProviderWorkspaceError('result ID is required')
        if not isinstance(export_format, str) or not export_format:
            raise ProviderWorkspaceError('result export format is required')
        context, _endpoint, _root = self.endpoint_service.workspace(server)
        exported = self.result_service.export(
            result_id, export_format, endpoint_id=context.endpoint_id
        )
        content = exported.pop('content')
        return {
            **exported,
            'content_base64': base64.b64encode(content).decode('ascii'),
            'media_type': self._export_media_type(export_format),
            'filename': f'cdeadmin-result-{result_id}.' + ('ddn-workspace.json' if export_format == 'ddn' else export_format),
        }

    @staticmethod
    def _export_media_type(export_format):
        media_types = {
            'csv': 'text/csv', 'json': 'application/json', 'ddn': 'application/json',
            'jsonl': 'application/x-ndjson',
            'xlsx': ('application/vnd.openxmlformats-officedocument.'
                     'spreadsheetml.sheet'),
            'svg': 'image/svg+xml', 'pdf': 'application/pdf',
        }
        return media_types.get(export_format, 'application/octet-stream')

    def compare_results(self, server, request):
        """Compare two retained redacted presentations from one endpoint."""
        if not isinstance(request, dict) or set(request) != {
                'left_result_id', 'right_result_id'}:
            raise ProviderWorkspaceError(
                'result comparison request is invalid'
            )
        values = (
            request.get('left_result_id'), request.get('right_result_id')
        )
        if any(not isinstance(item, str) or not item for item in values):
            raise ProviderWorkspaceError(
                'result comparison IDs are required'
            )
        context, _endpoint, _root = self.endpoint_service.workspace(server)
        return self.result_service.compare(
            values[0], values[1], endpoint_id=context.endpoint_id
        )

    def cancel(self, server, occurrence_id, database_target_id=Ellipsis):
        database_target_id = self._resolve_occurrence_target_id(
            occurrence_id, database_target_id
        )
        context, _endpoint, _root = self.endpoint_service.workspace(
            server, database_target_id=database_target_id
        )
        return self.studio_service.request_cancel(context, occurrence_id)

    def transaction(self, server, session_id, database_target_id=None):
        """Return the provider presentation without interpreting its state."""
        database_target_id = self._resolve_session_target_id(
            session_id, database_target_id
        )
        context, _endpoint, _root = self.endpoint_service.workspace(
            server, database_target_id=database_target_id
        )
        return self.studio_service.refresh_transaction(context, session_id)

    def transaction_action(
        self, server, session_id, action, database_target_id=None,
    ):
        """Dispatch a provider-owned transaction action without inference."""
        database_target_id = self._resolve_session_target_id(
            session_id, database_target_id
        )
        context, _endpoint, _root = self.endpoint_service.workspace(
            server, database_target_id=database_target_id
        )
        return self.studio_service.control_transaction(
            context, session_id, action
        )

    def close_session(
        self, server, session_id, database_target_id=None,
    ):
        """Release one provider session in its original database scope."""
        database_target_id = self._resolve_session_target_id(
            session_id, database_target_id
        )
        context, _endpoint, _root = self.endpoint_service.workspace(
            server, database_target_id=database_target_id
        )
        return self.studio_service.close_session(context, session_id)

    def reconnect_session(
        self, server, session_id, database_target_id=None,
    ):
        """Reconnect a retained provider session in its original database scope."""
        database_target_id = self._resolve_session_target_id(
            session_id, database_target_id
        )
        context, _endpoint, _root = self.endpoint_service.workspace(
            server, database_target_id=database_target_id
        )
        return self.studio_service.reconnect_session(context, session_id)

    def describe_surface_statement(self, server, session_id, source, database_target_id=None):
        database_target_id = self._resolve_session_target_id(session_id, database_target_id)
        context, _endpoint, _root = self.endpoint_service.workspace(
            server, database_target_id=database_target_id
        )
        return self.studio_service.describe_surface_statement(context, session_id, source)

    def recover_surface_transaction(self, server, database_target_id, resolution, gid):
        context, _endpoint, _root = self.endpoint_service.workspace(
            server, database_target_id=database_target_id
        )
        opened = self.open_session(server, 'postgresql-sql', database_target_id=database_target_id)
        session_id = opened['session_id']
        try:
            return self.studio_service.recover_surface_transaction(context, session_id, resolution, gid)
        finally:
            self.close_session(server, session_id, database_target_id)

    def convert_surface_field(self, server, request):
        if not isinstance(request, dict):
            raise ProviderWorkspaceError('Field conversion request must be an object')
        if request.get('pair') != 'postgresql-uuid-binary':
            return self._visual_admin_call(server, 'convert_surface_field', request)
        target = request.get('database_target_id')
        context, _endpoint, _root = self.endpoint_service.workspace(
            server, database_target_id=target
        )
        opened = self.open_session(server, 'postgresql-sql', database_target_id=target)
        session_id = opened['session_id']
        try:
            return self.studio_service.convert_surface_uuid(context, session_id, request)
        finally:
            self.close_session(server, session_id, target)

    def _visual_admin_call(self, server, method_name, request):
        _context, callback, payload = self._prepare_visual_admin_call(
            server, method_name, request
        )
        return callback(payload)

    def _prepare_visual_admin_call(self, server, method_name, request):
        """Resolve execution and invalidation against the same scope."""
        if not isinstance(request, dict):
            raise ProviderWorkspaceError(
                'visual administration request must be an object'
            )
        payload = copy.deepcopy(request)
        database_target_id = payload.pop('database_target_id', Ellipsis)
        if database_target_id == 'cdeadmin-server-scope':
            database_target_id = None
        elif database_target_id is not Ellipsis and (
                not isinstance(database_target_id, str) or
                not database_target_id):
            raise ProviderWorkspaceError(
                'database target identity is invalid'
            )
        target = payload.get('target_resource')
        if database_target_id is Ellipsis and isinstance(target, dict):
            extensions = target.get('extensions')
            cdeadmin = extensions.get('cdeadmin') if isinstance(
                extensions, dict
            ) else None
            candidate = cdeadmin.get('database_target_id') if isinstance(
                cdeadmin, dict
            ) else None
            if candidate == 'cdeadmin-server-scope':
                database_target_id = None
            elif candidate is not None:
                if not isinstance(candidate, str) or not candidate:
                    raise ProviderWorkspaceError(
                        'database target identity is invalid'
                    )
                database_target_id = candidate
        context, endpoint, _root = self.endpoint_service.workspace(
            server, database_target_id=database_target_id
        )
        if isinstance(database_target_id, str) and isinstance(target, dict):
            extensions = target.setdefault('extensions', {})
            if not isinstance(extensions, dict):
                raise ProviderWorkspaceError(
                    'target resource extensions are invalid'
                )
            cdeadmin = extensions.setdefault('cdeadmin', {})
            if not isinstance(cdeadmin, dict):
                raise ProviderWorkspaceError(
                    'target ScratchBird Studio extensions are invalid'
                )
            retained_target_id = cdeadmin.get('database_target_id')
            if retained_target_id not in {None, database_target_id}:
                raise ProviderWorkspaceError(
                    'target database identity conflicts with request scope'
                )
            cdeadmin['database_target_id'] = database_target_id
        binding = self.endpoint_service.provider_registry.resolve(context)
        callback = getattr(binding.instance, method_name, None)
        if not callable(callback):
            raise ProviderWorkspaceError(
                'endpoint provider has no visual administration contract'
            )
        # Route authority is server-side. Never accept a browser-supplied
        # route, even under the reserved internal key.
        payload.pop('_provider_route', None)
        payload['_provider_route'] = copy.deepcopy(endpoint['route'])
        return context, callback, payload

    @staticmethod
    def _principal_id(server):
        value = getattr(server, 'user_id', None)
        if isinstance(value, bool) or not isinstance(value, int):
            raise ProviderWorkspaceError(
                'workspace owner identity is unavailable'
            )
        return value


def init_app(
    app, endpoint_service, resource_service, studio_service, result_service,
    semantic_model_service=None, operation_bus=None,
    report_delivery_service=None, report_scheduler_service=None,
):
    from .transfer import init_app as init_transfer_app
    from .assets import init_app as init_project_assets
    from .monitoring_host import init_app as init_monitoring
    from .shell_authority import init_app as init_shell_authority

    init_transfer_app(app)
    init_project_assets(app)
    init_monitoring(app, endpoint_service)
    init_shell_authority(app)
    existing = app.extensions.get(APP_EXTENSION_KEY)
    if existing is not None:
        return existing
    service = ProviderWorkspaceService(
        endpoint_service, resource_service, studio_service, result_service,
        semantic_model_service, operation_bus, report_delivery_service,
        report_scheduler_service,
    )
    from .query_history import repository as query_history_repository
    service.query_history_factory = query_history_repository
    from .firebird_design_assets import FirebirdDesignAssets
    from .assets import service_for_app as asset_service
    from ..design_store.routes import (
        init_app as init_design_store_routes,
        process_for_app as design_process_for_app,
    )
    project_assets = asset_service(app)
    service.firebird_design_assets = FirebirdDesignAssets(project_assets)
    service.design_store = init_design_store_routes(app, project_assets)
    from pgadmin.cdeadmin.bi_jobs.routes import init_app as init_bi_job_routes
    init_bi_job_routes(app)
    from pgadmin.cdeadmin.user_dashboard.routes import (
        init_app as init_user_dashboard_routes,
    )
    init_user_dashboard_routes(app)
    from pgadmin.cdeadmin.estate.routes import init_app as init_estate_routes
    init_estate_routes(app)
    from pgadmin.cdeadmin.work_store.routes import init_app as init_work_asset_routes
    init_work_asset_routes(app)
    from pgadmin.cdeadmin.design_store.activity_routes import init_app as init_activity_routes
    init_activity_routes(app)
    from pgadmin.cdeadmin.data_developer.routes import init_app as init_masked_copy_routes
    init_masked_copy_routes(app)
    from pgadmin.cdeadmin.data_developer.source_routes import init_app as init_source_control_routes
    init_source_control_routes(app)
    from pgadmin.cdeadmin.data_developer.move_routes import init_app as init_move_data_routes
    init_move_data_routes(app)
    from pgadmin.cdeadmin.data_developer.etl_routes import init_app as init_etl_routes
    init_etl_routes(app)
    from pgadmin.cdeadmin.data_developer.cdc_routes import init_app as init_cdc_routes
    init_cdc_routes(app)
    from pgadmin.cdeadmin.data_developer.repl_routes import init_app as init_repl_routes
    init_repl_routes(app)
    from pgadmin.cdeadmin.report_templates.routes import init_app as init_report_template_routes
    init_report_template_routes(app)
    from pgadmin.cdeadmin.ai_governance.routes import (
        attach_lock_hook as attach_ai_lock_hook, init_app as init_ai_governance_routes,
    )
    init_ai_governance_routes(app)
    attach_ai_lock_hook(app)
    try:
        from pgadmin.cdeadmin.ai_governance.studio_broker import install_data_manager_broker
        install_data_manager_broker(app, service)
    except Exception:  # noqa: BLE001 - without the broker a database connector stays unconfigured, and says so
        app.logger.exception('The AI database session broker could not be installed')
    service.design_process = design_process_for_app(app)
    import atexit
    atexit.register(service.firebird_events.close)
    atexit.register(service.firebird_traces.close)
    app.extensions[APP_EXTENSION_KEY] = service
    if semantic_model_service is not None:
        from pgadmin.cdeadmin.bi import init_app as init_bi
        service.bi_service = init_bi(
            app, semantic_model_service, studio_service, result_service)
        from pgadmin.cdeadmin.bi.alerts import init_app as init_bi_alerts
        service.bi_alert_service = init_bi_alerts(
            app, service.bi_service, endpoint_service,
            report_scheduler_service, report_delivery_service)
        from pgadmin.cdeadmin.bi.embeds import init_app as init_bi_embeds
        service.bi_embed_service = init_bi_embeds(
            app, service.bi_service, endpoint_service,
            report_scheduler_service)
    from pgadmin.cdeadmin.data_developer.etl_schedule_routes import init_app as init_etl_schedule
    service.dd_schedule_services = init_etl_schedule(app, endpoint_service, report_scheduler_service)
    from .mysql_retention_schedule import init_app as init_mysql_retention_schedule
    init_mysql_retention_schedule(app, service)
    from .mysql_physical_retention_schedule import init_app as init_mysql_physical_schedule
    init_mysql_physical_schedule(app, service)
    from .mysql_physical_check_schedule import init_app as init_mysql_check_schedule
    init_mysql_check_schedule(app, service)
    from .mysql_physical_backup_schedule import init_app as init_mysql_backup_schedule
    init_mysql_backup_schedule(app,service)
    from .object_dashboard_host import init_app as init_object_dashboard
    service.object_dashboard_host = init_object_dashboard(app, service)
    from .security_authority import init_app as init_security_authority
    service.security_authority = init_security_authority(app, service)
    return service


def service_for_app(app):
    try:
        return app.extensions[APP_EXTENSION_KEY]
    except (AttributeError, KeyError) as exc:
        raise ProviderWorkspaceError(
            'ScratchBird Studio provider workspace is not initialized'
        ) from exc
