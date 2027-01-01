##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Authenticated Flask routes for the SBN DesignStore and StoreDDNProcess."""

from __future__ import annotations

import base64
import json
import os
from typing import Any

import config as app_config_module

from .bi_ddn import (
    BIDesignSync,
    carry_drill_filter_context,
    compile_bi_question_sql,
    ddn_to_dashboard,
    ddn_to_question,
    sql_to_bi_question_model,
)
from .cube_ddn import (
    CubeDesignSync,
    ddn_to_semantic_model,
    preview_cube_materialization_plan,
)
from .screen_mesh_ddn import (
    ScreenMeshSync,
    list_available_descriptor_forms,
)
from .service import (
    APP_EXTENSION_KEY,
    DesignStore,
    DesignStoreConflict,
    DesignStoreError,
    DesignStoreForbidden,
    DesignStoreNotFound,
)
from .shared_ddn import (
    StoreDDNProcess,
    build_four_level_erd_ddn,
    compute_server_layout,
    compute_system_diagram_drift,
    convert_erd_design_engine,
    preview_erd_alter_plan,
    propose_system_diagram_change,
)

PROCESS_EXTENSION_KEY = 'cdeadmin_store_ddn_process'
SEMANTIC_SERVICE_EXTENSION_KEY = 'cdeadmin_semantic_model_service'
_ACCESS_RANK = {'viewer': 1, 'editor': 2, 'manager': 3, 'owner': 4}


def _semantic_service_for_app(app):
    svc = app.extensions.get(SEMANTIC_SERVICE_EXTENSION_KEY)
    if svc is not None:
        return svc
    try:
        from pgadmin.cdeadmin.semantic_models import SemanticModelService
        return SemanticModelService()
    except Exception:
        return None


def _bi_sync_for_app(
    app,
    store: DesignStore,
    proc: StoreDDNProcess,
) -> BIDesignSync:
    secret = str(
        app.config.get('CDEADMIN_BI_DEVICE_SECRET')
        or app.config.get('SECRET_KEY')
        or 'scratchrobin-bi-device-secret'
    )
    return BIDesignSync(store, proc, token_secret=secret)


def _resolve_app_store_path(app) -> str | None:
    explicit_env = os.environ.get('CDEADMIN_DESIGN_STORE_PATH')
    if explicit_env:
        return explicit_env
    cfg_path = app.config.get('CDEADMIN_DESIGN_STORE_PATH')
    default_init = getattr(
        app_config_module, '_DEFAULT_CDEADMIN_DESIGN_STORE_PATH', None
    )
    sqlite_cfg = app.config.get('SQLITE_PATH')
    data_dir_cfg = app.config.get('DATA_DIR')
    if cfg_path and cfg_path != default_init:
        return str(cfg_path)
    if sqlite_cfg:
        sqlite_dir = os.path.dirname(os.path.abspath(str(sqlite_cfg)))
        if default_init and sqlite_dir != os.path.dirname(
            os.path.abspath(str(default_init))
        ):
            return os.path.join(sqlite_dir, 'designs.fdb')
    if data_dir_cfg:
        data_dir = os.path.abspath(str(data_dir_cfg))
        if default_init and data_dir != os.path.dirname(
            os.path.abspath(str(default_init))
        ):
            return os.path.join(data_dir, 'designs.fdb')
    return str(cfg_path) if cfg_path else None


def init_app(app, project_asset_service=None) -> DesignStore:
    """Register the shared DesignStore, StoreDDNProcess and HTTP blueprint."""
    existing = app.extensions.get(APP_EXTENSION_KEY)
    if existing is not None:
        return existing
    db_path = _resolve_app_store_path(app)
    store = DesignStore(db_path=db_path)
    process = StoreDDNProcess(store)
    app.extensions[APP_EXTENSION_KEY] = store
    app.extensions[PROCESS_EXTENSION_KEY] = process
    _register_routes(app, project_asset_service)
    return store


def store_for_app(app) -> DesignStore:
    try:
        return app.extensions[APP_EXTENSION_KEY]
    except (AttributeError, KeyError) as exc:
        raise DesignStoreError(
            'ScratchBird Studio design store is not initialized'
        ) from exc


def process_for_app(app) -> StoreDDNProcess:
    try:
        return app.extensions[PROCESS_EXTENSION_KEY]
    except (AttributeError, KeyError) as exc:
        store = store_for_app(app)
        process = StoreDDNProcess(store)
        app.extensions[PROCESS_EXTENSION_KEY] = process
        return process


def _check_project_access(
    project_asset_service,
    user_id: int,
    role_ids: tuple[int, ...],
    project_id: str,
    needed: str,
) -> str:
    """Verify project access when ProjectAssetService has a project record."""
    if project_asset_service is None:
        return 'owner'
    try:
        state = project_asset_service.project_state(
            user_id, role_ids, project_id
        )
        access = state.get('access') or 'viewer'
    except Exception:
        # If the project is not registered in legacy project_assets, allow
        # authenticated user access scoped by project_id in designs.fdb.
        return 'owner'
    if _ACCESS_RANK.get(access, 0) < _ACCESS_RANK.get(needed, 1):
        raise DesignStoreForbidden(
            f'Project {needed} access is required for this design action'
        )
    return access


def _register_routes(app, project_asset_service) -> None:
    from flask import Blueprint, Response, current_app, jsonify, request
    from flask_security import current_user
    from pgadmin.user_login_check import pga_login_required
    try:
        from pgadmin.utils.csrf import pgCSRFProtect

        csrf_exempt = pgCSRFProtect.exempt
    except Exception:  # pragma: no cover
        def csrf_exempt(fn):
            return fn

    api = Blueprint('cdeadmin_design_store', __name__)

    def principal() -> tuple[int, tuple[int, ...]]:
        uid = int(getattr(current_user, 'id', 1) or 1)
        roles = tuple(
            int(r.id) for r in getattr(current_user, 'roles', ())
            if getattr(r, 'id', None) is not None
        )
        return uid, roles

    def invoke(callback):
        store = store_for_app(current_app)
        process = process_for_app(current_app)
        try:
            return jsonify(success=1, data=callback(store, process))
        except DesignStoreError as exc:
            payload: dict[str, Any] = {'success': 0, 'errormsg': str(exc)}
            if isinstance(exc, DesignStoreConflict):
                payload['code'] = exc.code
            return jsonify(**payload), exc.status_code
        except Exception:
            current_app.logger.exception('Unexpected design store failure')
            return (
                jsonify(
                    success=0,
                    errormsg='Design store request failed.',
                ),
                500,
            )

    @api.route(
        '/cdeadmin/api/projects/<project_id>/designs',
        methods=['GET', 'POST'],
    )
    @pga_login_required
    def designs(project_id: str):
        uid, role_ids = principal()
        if request.method == 'GET':
            _check_project_access(
                project_asset_service, uid, role_ids, project_id, 'viewer'
            )
            kind = request.args.get('kind') or None
            query = request.args.get('q') or None
            if query:
                return invoke(
                    lambda store, _proc: store.search(
                        query, project_id=project_id, kind=kind
                    )
                )
            return invoke(
                lambda store, _proc: store.list_designs(
                    project_id=project_id, kind=kind
                )
            )

        _check_project_access(
            project_asset_service, uid, role_ids, project_id, 'editor'
        )
        body = request.get_json(silent=True) or {}
        mode = body.get('mode') or 'create'
        if mode == 'import_physical_erd':
            return invoke(
                lambda store, _proc: store.import_physical_erd_workspace(
                    project_id=project_id,
                    key=str(body.get('key') or ''),
                    title=str(body.get('title') or body.get('key') or ''),
                    workspace=body.get('workspace') or body.get('ddn_text'),
                    actor_id=uid,
                    note=str(body.get('note') or ''),
                )
            )
        if mode == 'import_ddn':
            return invoke(
                lambda store, _proc: store.import_ddn(
                    project_id=project_id,
                    key=str(body.get('key') or ''),
                    kind=str(body.get('kind') or 'erd'),
                    title=str(body.get('title') or body.get('key') or ''),
                    ddn_or_workspace=(
                        body.get('workspace') or body.get('ddn_text') or ''
                    ),
                    actor_id=uid,
                    origin=str(body.get('origin') or 'import:file'),
                    loss_report=body.get('loss_report'),
                    observe_resources=bool(
                        body.get('observe_resources', False)
                    ),
                    note=str(body.get('note') or ''),
                )
            )
        if mode == 'create_erd':
            title = str(body.get('title') or body.get('key') or 'Data Model')
            ddn_text = build_four_level_erd_ddn(
                title=title,
                conceptual_entities=body.get('conceptual_entities'),
                logical_entities=body.get('logical_entities'),
                physical_tables=body.get('physical_tables'),
                deployment_nodes=body.get('deployment_nodes'),
                level_links=body.get('level_links'),
                extensions=body.get('extensions'),
            )
            return invoke(
                lambda store, _proc: store.create_design(
                    project_id=project_id,
                    key=str(body.get('key') or ''),
                    kind='erd',
                    title=title,
                    ddn_text=ddn_text,
                    actor_id=uid,
                    status=str(body.get('status') or 'draft'),
                    note=str(body.get('note') or ''),
                    origin=str(body.get('origin') or 'local'),
                    observe_resources=bool(
                        body.get('observe_resources', False)
                    ),
                )
            )
        if mode == 'create_cube':
            return invoke(
                lambda store, proc: CubeDesignSync(
                    store,
                    proc,
                    _semantic_service_for_app(current_app),
                ).create_cube(
                    project_id=project_id,
                    key=str(body.get('key') or ''),
                    title=str(
                        body.get('title') or body.get('key') or 'New Cube'
                    ),
                    actor_id=uid,
                    model=body.get('model'),
                    endpoint_id=body.get('endpoint_id'),
                    note=str(body.get('note') or ''),
                )['design']
            )
        if mode == 'import_cube_store':
            return invoke(
                lambda store, proc: CubeDesignSync(
                    store,
                    proc,
                    _semantic_service_for_app(current_app),
                ).import_from_semantic_store(
                    project_id=project_id,
                    key=str(body.get('key') or ''),
                    actor_id=uid,
                    endpoint_id=str(body.get('endpoint_id') or ''),
                    model_id=str(body.get('model_id') or ''),
                    note=str(body.get('note') or ''),
                )['design']
            )
        if mode == 'create_question':
            return invoke(
                lambda store, proc: _bi_sync_for_app(
                    current_app, store, proc
                ).create_question(
                    project_id=project_id,
                    key=str(body.get('key') or ''),
                    title=str(
                        body.get('title') or body.get('key') or 'New Question'
                    ),
                    actor_id=uid,
                    question=body.get('question'),
                    endpoint_id=str(
                        body.get('endpoint_id') or 'default-endpoint'
                    ),
                    note=str(body.get('note') or ''),
                )['design']
            )
        if mode == 'create_dashboard':
            return invoke(
                lambda store, proc: _bi_sync_for_app(
                    current_app, store, proc
                ).create_dashboard(
                    project_id=project_id,
                    key=str(body.get('key') or ''),
                    title=str(
                        body.get('title') or body.get('key') or 'New Dashboard'
                    ),
                    actor_id=uid,
                    dashboard=body.get('dashboard'),
                    note=str(body.get('note') or ''),
                )['design']
            )
        if mode == 'import_superset':
            raw_bundle = body.get('bundle')
            if raw_bundle is None and body.get('zip_base64'):
                raw_bundle = base64.b64decode(str(body['zip_base64']))
            return invoke(
                lambda store, proc: _bi_sync_for_app(
                    current_app, store, proc
                ).import_superset_zip(
                    raw_bundle or {},
                    project_id=project_id,
                    actor_id=uid,
                    endpoint_id=str(
                        body.get('endpoint_id') or 'default-endpoint'
                    ),
                    key_prefix=str(body.get('key_prefix') or 'superset'),
                )
            )
        if mode == 'import_metabase':
            raw_bundle = body.get('bundle')
            if raw_bundle is None and body.get('bundle_base64'):
                raw_bundle = base64.b64decode(str(body['bundle_base64']))
            return invoke(
                lambda store, proc: _bi_sync_for_app(
                    current_app, store, proc
                ).import_metabase_bundle(
                    raw_bundle or {},
                    project_id=project_id,
                    actor_id=uid,
                    endpoint_id=str(
                        body.get('endpoint_id') or 'default-endpoint'
                    ),
                    key_prefix=str(body.get('key_prefix') or 'metabase'),
                )
            )
        if mode == 'import_legacy_bi':
            bi_svc = current_app.extensions.get('cdeadmin_bi_service')
            return invoke(
                lambda store, proc: _bi_sync_for_app(
                    current_app, store, proc
                ).import_legacy_bi_store(
                    body.get('bundle'),
                    project_id=project_id,
                    actor_id=uid,
                    endpoint_id=str(
                        body.get('endpoint_id') or 'default-endpoint'
                    ),
                    key_prefix=str(body.get('key_prefix') or 'legacy_bi'),
                    bi_service=bi_svc,
                    dashboard_service=(
                        getattr(bi_svc, 'dashboards', None)
                        if bi_svc is not None
                        else None
                    ),
                    semantic_service=_semantic_service_for_app(current_app),
                )
            )
        if mode == 'create_screen_mesh':
            return invoke(
                lambda store, proc: ScreenMeshSync(
                    store, proc
                ).create_screen_mesh(
                    project_id=project_id,
                    key=str(body.get('key') or ''),
                    title=str(
                        body.get('title')
                        or body.get('key')
                        or 'New Screen Mesh'
                    ),
                    actor_id=uid,
                    mesh=body.get('mesh'),
                    form_reference=body.get('form_reference'),
                    note=str(body.get('note') or ''),
                )['design']
            )
        if mode == 'import_descriptor_mesh':
            return invoke(
                lambda store, proc: ScreenMeshSync(
                    store, proc
                ).import_descriptor_form(
                    project_id=project_id,
                    actor_id=uid,
                    key=body.get('key'),
                    engine=body.get('engine'),
                    form_key=body.get('form_key'),
                    form_reference=body.get('form_reference'),
                    qa_manifest=body.get('qa_manifest'),
                    note=str(body.get('note') or ''),
                )
            )
        return invoke(
            lambda store, _proc: store.create_design(
                project_id=project_id,
                key=str(body.get('key') or ''),
                kind=str(body.get('kind') or 'erd'),
                title=str(body.get('title') or body.get('key') or ''),
                ddn_text=str(body.get('ddn_text') or ''),
                actor_id=uid,
                status=str(body.get('status') or 'draft'),
                note=str(body.get('note') or ''),
                origin=str(body.get('origin') or 'local'),
                loss_report=body.get('loss_report'),
                observe_resources=bool(body.get('observe_resources', False)),
            )
        )

    @api.route(
        '/cdeadmin/api/projects/<project_id>/designs/<design_id>',
        methods=['GET', 'PUT', 'DELETE'],
    )
    @pga_login_required
    def design_detail(project_id: str, design_id: str):
        uid, role_ids = principal()
        if request.method == 'GET':
            _check_project_access(
                project_asset_service, uid, role_ids, project_id, 'viewer'
            )
            version = request.args.get('version', type=int)
            active_only = request.args.get('active_only') in ('1', 'true')
            view_id = request.args.get('view') or None
            tile_size = request.args.get('tile_size', default=1024, type=int)
            return invoke(
                lambda _store, proc: proc.open_session(
                    design_id,
                    version=version,
                    active_only=active_only,
                    view_id=view_id,
                    tile_size=tile_size,
                )
            )
        if request.method == 'DELETE':
            _check_project_access(
                project_asset_service, uid, role_ids, project_id, 'manager'
            )
            body = request.get_json(silent=True) or {}
            return invoke(
                lambda store, _proc: store.delete_design(
                    design_id,
                    expected_head_version=body.get('expected_head_version'),
                )
            )

        _check_project_access(
            project_asset_service, uid, role_ids, project_id, 'editor'
        )
        body = request.get_json(silent=True) or {}
        return invoke(
            lambda _store, proc: proc.save_from_ddn(
                design_id,
                expected_head_version=int(
                    body.get('expected_head_version') or 0
                ),
                ddn_or_workspace=(
                    body.get('workspace') or body.get('ddn_text') or ''
                ),
                actor_id=uid,
                pinned_positions=body.get('pinned_positions'),
                status=str(body.get('status') or 'draft'),
                note=str(body.get('note') or ''),
                origin=str(body.get('origin') or 'local'),
                loss_report=body.get('loss_report'),
                observe_resources=bool(body.get('observe_resources', False)),
                allow_conflict_note=bool(
                    body.get('allow_conflict_note', False)
                ),
            )
        )

    @api.route(
        '/cdeadmin/api/projects/<project_id>/designs/<design_id>/versions',
        methods=['GET'],
    )
    @pga_login_required
    def design_versions(project_id: str, design_id: str):
        uid, role_ids = principal()
        _check_project_access(
            project_asset_service, uid, role_ids, project_id, 'viewer'
        )
        return invoke(lambda store, _proc: store.list_versions(design_id))

    @api.route(
        '/cdeadmin/api/projects/<project_id>/designs/<design_id>'
        '/versions/<int:version>/status',
        methods=['POST'],
    )
    @pga_login_required
    def version_status(project_id: str, design_id: str, version: int):
        uid, role_ids = principal()
        _check_project_access(
            project_asset_service, uid, role_ids, project_id, 'editor'
        )
        body = request.get_json(silent=True) or {}
        return invoke(
            lambda store, _proc: store.advance_status(
                design_id,
                version,
                str(body.get('status') or ''),
                actor_id=uid,
            )
        )

    def _may_accept_cube() -> bool:
        """One permission accepts a cube (DP-D26): administrators hold it by default (the one user does in desktop mode), others when it is granted."""
        import config
        if not getattr(config, 'SERVER_MODE', True):
            return True
        has_role = getattr(current_user, 'has_role', None)
        if has_role and has_role('Administrator'):
            return True
        has_permission = getattr(current_user, 'has_permission', None)
        return bool(callable(has_permission) and has_permission('design.cube.accept'))

    @api.route(
        '/cdeadmin/api/projects/<project_id>/designs/<design_id>'
        '/versions/<int:version>/accept-preview',
        methods=['POST'],
    )
    @pga_login_required
    def version_accept_preview(project_id: str, design_id: str, version: int):
        uid, role_ids = principal()
        _check_project_access(project_asset_service, uid, role_ids, project_id, 'viewer')
        body = request.get_json(silent=True) or {}

        def _preview(store: DesignStore, proc: StoreDDNProcess):
            if store.get_design(design_id, version=version)['kind'] != 'cube':
                raise DesignStoreConflict('Only a cube has database changes to review before it is accepted.')
            out = CubeDesignSync(store, proc, _semantic_service_for_app(current_app)).accept_preview(
                design_id, version, target_engine=str(body.get('target_engine') or 'postgresql'))
            out['may_accept'] = _may_accept_cube()
            return out

        return invoke(_preview)

    @api.route(
        '/cdeadmin/api/projects/<project_id>/designs/<design_id>'
        '/versions/<int:version>/accept',
        methods=['POST'],
    )
    @pga_login_required
    def version_accept(project_id: str, design_id: str, version: int):
        uid, role_ids = principal()
        access = _check_project_access(
            project_asset_service, uid, role_ids, project_id, 'viewer'
        )
        has_perm = _ACCESS_RANK.get(access, 0) >= _ACCESS_RANK['manager']
        body = request.get_json(silent=True) or {}
        if body.get('has_scratchrobin_permission') is False:
            has_perm = False

        def _accept_version(store: DesignStore, proc: StoreDDNProcess):
            design = store.get_design(design_id, version=version)
            if design['kind'] == 'cube':
                if not _may_accept_cube():
                    raise DesignStoreForbidden(
                        'Accepting a cube needs the permission to accept cubes '
                        '(design.cube.accept), held by administrators by default.'
                    )
                accepted = CubeDesignSync(
                    store,
                    proc,
                    _semantic_service_for_app(current_app),
                ).accept_cube(
                    design_id,
                    version,
                    actor_id=uid,
                    has_scratchrobin_permission=has_perm,
                    require_git_review=bool(
                        body.get('require_git_review', False)
                    ),
                    git_review_ref=body.get('git_review_ref'),
                    endpoint_id=body.get('endpoint_id'),
                    target_engine=str(
                        body.get('target_engine') or 'postgresql'
                    ),
                    comment=str(body.get('comment') or ''),
                    materialization_reviewed=bool(
                        body.get('materialization_reviewed', False)
                    ),
                )
                return {
                    **accepted['design'],
                    'applied_semantic_model': (
                        accepted['applied_semantic_model']
                    ),
                    'materialization_review_plan': (
                        accepted['materialization_review_plan']
                    ),
                }
            if design['kind'] in ('question', 'dashboard'):
                if bool(body.get('require_git_review', False)) and not (
                    str(body.get('git_review_ref') or '').strip()
                ):
                    raise DesignStoreForbidden(
                        'Git review reference is required before accepting '
                        'this BI design'
                    )
                approval = (
                    str(body.get('git_review_ref') or '').strip()
                    or str(body.get('comment') or '').strip()
                    or None
                )
                accepted = _bi_sync_for_app(
                    current_app, store, proc
                ).accept_bi_design(
                    design_id,
                    version,
                    actor_id=uid,
                    approval_ref=approval,
                    authorized=has_perm,
                    actor_kind=str(body.get('actor_kind') or 'human'),
                )
                return {
                    **accepted['design'],
                    'outward_effects_activated': False,
                    'active_outward_effects': (
                        accepted['active_outward_effects']
                    ),
                }
            return proc.accept_with_policy(
                design_id,
                version,
                actor_id=uid,
                has_scratchrobin_permission=has_perm,
                require_git_review=bool(body.get('require_git_review', False)),
                git_review_ref=body.get('git_review_ref'),
                comment=str(body.get('comment') or ''),
            )

        return invoke(_accept_version)

    @api.route(
        '/cdeadmin/api/projects/<project_id>/designs/<design_id>'
        '/versions/<int:version>/rollback',
        methods=['POST'],
    )
    @pga_login_required
    def version_rollback(project_id: str, design_id: str, version: int):
        uid, role_ids = principal()
        _check_project_access(
            project_asset_service, uid, role_ids, project_id, 'manager'
        )
        body = request.get_json(silent=True) or {}
        return invoke(
            lambda store, _proc: store.rollback_to_version(
                design_id,
                version,
                actor_id=uid,
                comment=str(body.get('comment') or ''),
            )
        )

    @api.route(
        '/cdeadmin/api/projects/<project_id>/designs/<design_id>/branch',
        methods=['POST'],
    )
    @pga_login_required
    def design_branch(project_id: str, design_id: str):
        uid, role_ids = principal()
        _check_project_access(
            project_asset_service, uid, role_ids, project_id, 'editor'
        )
        body = request.get_json(silent=True) or {}
        return invoke(
            lambda store, _proc: store.branch_draft_from_accepted(
                design_id,
                actor_id=uid,
                note=str(body.get('note') or ''),
            )
        )

    @api.route(
        '/cdeadmin/api/projects/<project_id>/designs/<design_id>'
        '/bindings/<binding_id>/confirm',
        methods=['POST'],
    )
    @pga_login_required
    def binding_confirm(
        project_id: str, design_id: str, binding_id: str
    ):
        uid, role_ids = principal()
        _check_project_access(
            project_asset_service, uid, role_ids, project_id, 'editor'
        )
        body = request.get_json(silent=True) or {}
        return invoke(
            lambda store, _proc: store.confirm_binding(
                binding_id,
                actor_id=uid,
                new_target_ref=body.get('new_target_ref'),
            )
        )

    @api.route(
        '/cdeadmin/api/projects/<project_id>/designs/<design_id>/includes',
        methods=['POST'],
    )
    @pga_login_required
    def design_includes(project_id: str, design_id: str):
        uid, role_ids = principal()
        _check_project_access(
            project_asset_service, uid, role_ids, project_id, 'editor'
        )
        body = request.get_json(silent=True) or {}
        return invoke(
            lambda _store, proc: proc.include_design(
                design_id,
                int(body.get('version') or 1),
                depends_on_design_id=str(
                    body.get('depends_on_design_id') or ''
                ),
                pin_version=bool(body.get('pin_version', True)),
                explicit_version=body.get('explicit_version'),
            )
        )

    @api.route(
        '/cdeadmin/api/projects/<project_id>/designs/<design_id>/layout',
        methods=['POST'],
    )
    @pga_login_required
    def design_layout(project_id: str, design_id: str):
        uid, role_ids = principal()
        _check_project_access(
            project_asset_service, uid, role_ids, project_id, 'viewer'
        )
        body = request.get_json(silent=True) or {}

        def _compute(store: DesignStore, _proc: StoreDDNProcess):
            ddn_text = body.get('ddn_text')
            if not ddn_text:
                design = store.get_design(
                    design_id, version=body.get('version')
                )
                ddn_text = design['version']['ddn_text']
            return compute_server_layout(
                ddn_text,
                view_id=body.get('view_id'),
                pinned_positions=body.get('pinned_positions'),
                tile_size=int(body.get('tile_size') or 1024),
            )

        return invoke(_compute)

    @api.route(
        '/cdeadmin/api/projects/<project_id>/designs/<design_id>/export',
        methods=['GET'],
    )
    @pga_login_required
    def design_export(project_id: str, design_id: str):
        uid, role_ids = principal()
        _check_project_access(
            project_asset_service, uid, role_ids, project_id, 'viewer'
        )
        version = request.args.get('version', type=int)
        entry = request.args.get('entry') or None
        view = request.args.get('view') or None
        return invoke(
            lambda store, _proc: store.export_ddn(
                design_id, version=version, entry=entry, view=view
            )
        )

    @api.route(
        '/cdeadmin/api/projects/<project_id>/designs/<design_id>/erd/convert',
        methods=['POST'],
    )
    @pga_login_required
    def erd_convert(project_id: str, design_id: str):
        uid, role_ids = principal()
        _check_project_access(
            project_asset_service, uid, role_ids, project_id, 'editor'
        )
        body = request.get_json(silent=True) or {}

        def _convert(store: DesignStore, proc: StoreDDNProcess):
            design = store.get_design(
                design_id, version=body.get('version')
            )
            converted = convert_erd_design_engine(
                design['version']['ddn_text'],
                source_engine=str(body.get('source_engine') or 'sqlite'),
                target_engine=str(body.get('target_engine') or 'duckdb'),
                custom_type_map=body.get('custom_type_map'),
                loss_choices=body.get('loss_choices'),
                strict=bool(body.get('strict', True)),
            )
            if body.get('save_version'):
                saved = proc.save_from_ddn(
                    design_id,
                    expected_head_version=design['head_version'],
                    ddn_or_workspace=converted['ddn_text'],
                    actor_id=uid,
                    note=str(
                        body.get('note')
                        or f'Converted to {body.get("target_engine")}'
                    ),
                    origin='conversion:engine',
                    loss_report=converted['loss_report'],
                )
                return {**converted, 'saved': saved}
            return converted

        return invoke(_convert)

    @api.route(
        '/cdeadmin/api/projects/<project_id>/designs/<design_id>/erd/drift',
        methods=['POST'],
    )
    @pga_login_required
    def erd_drift(project_id: str, design_id: str):
        uid, role_ids = principal()
        _check_project_access(
            project_asset_service, uid, role_ids, project_id, 'viewer'
        )
        body = request.get_json(silent=True) or {}

        def _drift(store: DesignStore, _proc: StoreDDNProcess):
            design = store.get_design(
                design_id, version=body.get('version')
            )
            if body.get('propose_change'):
                return propose_system_diagram_change(
                    design_id=design_id,
                    version=design['version']['version'],
                    element_id=str(body.get('element_id') or ''),
                    action=str(body.get('action') or ''),
                    parameters=body.get('parameters'),
                    actor_id=uid,
                )
            return compute_system_diagram_drift(
                design['version']['ddn_text'],
                body.get('live_nodes') or [],
            )

        return invoke(_drift)

    @api.route(
        '/cdeadmin/api/projects/<project_id>/designs/<design_id>/erd/model',
        methods=['POST'],
    )
    @pga_login_required
    def erd_model(project_id: str, design_id: str):
        uid, role_ids = principal()
        _check_project_access(
            project_asset_service, uid, role_ids, project_id, 'editor'
        )
        body = request.get_json(silent=True) or {}

        def _save_model(store: DesignStore, proc: StoreDDNProcess):
            design = store.get_design(design_id)
            title = str(body.get('title') or design['title'])
            ddn_text = build_four_level_erd_ddn(
                title=title,
                conceptual_entities=body.get('conceptual_entities'),
                logical_entities=body.get('logical_entities'),
                physical_tables=body.get('physical_tables'),
                deployment_nodes=body.get('deployment_nodes'),
                level_links=body.get('level_links'),
                extensions=body.get('extensions'),
            )
            return proc.save_from_ddn(
                design_id,
                expected_head_version=int(
                    body.get('expected_head_version')
                    or design['head_version']
                ),
                ddn_or_workspace=ddn_text,
                actor_id=uid,
                pinned_positions=body.get('pinned_positions'),
                status=str(body.get('status') or 'draft'),
                note=str(body.get('note') or 'Updated ERD model'),
                observe_resources=bool(body.get('observe_resources', False)),
            )

        return invoke(_save_model)

    @api.route(
        '/cdeadmin/api/projects/<project_id>/designs/<design_id>'
        '/erd/alter-plan',
        methods=['POST'],
    )
    @pga_login_required
    def erd_alter_plan(project_id: str, design_id: str):
        uid, role_ids = principal()
        _check_project_access(
            project_asset_service, uid, role_ids, project_id, 'viewer'
        )
        body = request.get_json(silent=True) or {}
        return invoke(
            lambda store, _proc: preview_erd_alter_plan(
                store,
                design_id,
                base_version=body.get('base_version'),
                desired_version=body.get('desired_version'),
                selected_difference_ids=body.get('selected_difference_ids'),
                target_engine=str(body.get('target_engine') or 'sqlite'),
                catalog_snapshot=body.get('catalog_snapshot'),
                handoff_options=body.get('handoff_options'),
            )
        )

    @api.route(
        '/cdeadmin/api/projects/<project_id>/designs/<design_id>/git',
        methods=['POST'],
    )
    @pga_login_required
    def design_git(project_id: str, design_id: str):
        uid, role_ids = principal()
        body = request.get_json(silent=True) or {}
        action = str(body.get('action') or 'drift')
        needed = 'viewer' if action == 'drift' else 'editor'
        _check_project_access(
            project_asset_service, uid, role_ids, project_id, needed
        )

        def _git_op(store: DesignStore, _proc: StoreDDNProcess):
            if action == 'link':
                return store.link_git(
                    design_id,
                    repository=str(body.get('repository') or ''),
                    path=str(body.get('path') or ''),
                    branch=str(body.get('branch') or 'main'),
                )
            if action == 'save':
                if body.get('repository') and body.get('path'):
                    store.link_git(
                        design_id,
                        repository=str(body.get('repository')),
                        path=str(body.get('path')),
                        branch=str(body.get('branch') or 'main'),
                    )
                return store.export_to_git(
                    design_id,
                    str(body.get('repo_root') or body.get('repository') or ''),
                    version=body.get('version'),
                    commit=bool(body.get('commit', False)),
                )
            if action == 'load':
                if body.get('repository') and body.get('path'):
                    store.link_git(
                        design_id,
                        repository=str(body.get('repository')),
                        path=str(body.get('path')),
                        branch=str(body.get('branch') or 'main'),
                    )
                return store.import_from_git(
                    design_id,
                    str(body.get('repo_root') or body.get('repository') or ''),
                    actor_id=uid,
                    note=str(body.get('note') or ''),
                )
            if action == 'drift':
                return store.check_git_drift(
                    design_id,
                    repo_root=body.get('repo_root'),
                    remote_ddn_text=body.get('remote_ddn_text'),
                )
            raise DesignStoreError(f'Unsupported Git action: {action!r}')

        return invoke(_git_op)

    @api.route(
        '/cdeadmin/api/projects/<project_id>/designs/<design_id>/cube/model',
        methods=['GET', 'POST'],
    )
    @pga_login_required
    def cube_model_route(project_id: str, design_id: str):
        uid, role_ids = principal()
        if request.method == 'GET':
            _check_project_access(
                project_asset_service, uid, role_ids, project_id, 'viewer'
            )
            version = request.args.get('version', type=int)
            locale = (request.args.get('locale') or '').strip()

            def _read_cube(store: DesignStore, _proc: StoreDDNProcess):
                design = store.get_design(design_id, version=version)
                parsed = ddn_to_semantic_model(design['version']['ddn_text'])
                out: dict[str, Any] = {'design': design, 'cube': parsed}
                if locale:
                    from pgadmin.cdeadmin.semantic_models import localize_model

                    out['localized_model'] = localize_model(
                        parsed['model'], locale
                    )
                return out

            return invoke(_read_cube)

        _check_project_access(
            project_asset_service, uid, role_ids, project_id, 'editor'
        )
        body = request.get_json(silent=True) or {}

        def _save_cube(store: DesignStore, proc: StoreDDNProcess):
            design = store.get_design(design_id)
            sync = CubeDesignSync(
                store, proc, _semantic_service_for_app(current_app)
            )
            return sync.save_cube_model(
                design_id,
                expected_head_version=int(
                    body.get('expected_head_version')
                    or design['head_version']
                ),
                actor_id=uid,
                model=body.get('model'),
                ddn_text=body.get('ddn_text'),
                cube_notes=body.get('cube_notes'),
                pinned_positions=body.get('pinned_positions'),
                status=str(body.get('status') or 'draft'),
                note=str(body.get('note') or 'Updated cube design'),
            )

        return invoke(_save_cube)

    @api.route(
        '/cdeadmin/api/projects/<project_id>/designs/<design_id>'
        '/cube/sync-active',
        methods=['POST'],
    )
    @pga_login_required
    def cube_sync_active(project_id: str, design_id: str):
        uid, role_ids = principal()
        _check_project_access(
            project_asset_service, uid, role_ids, project_id, 'editor'
        )
        body = request.get_json(silent=True) or {}
        return invoke(
            lambda store, proc: CubeDesignSync(
                store, proc, _semantic_service_for_app(current_app)
            ).sync_draft_with_active(
                design_id,
                actor_id=uid,
                note=str(body.get('note') or ''),
            )
        )

    @api.route(
        '/cdeadmin/api/projects/<project_id>/designs/<design_id>'
        '/cube/leave-accepted',
        methods=['POST'],
    )
    @pga_login_required
    def cube_leave_accepted(project_id: str, design_id: str):
        uid, role_ids = principal()
        body = request.get_json(silent=True) or {}
        mode = str(body.get('mode') or 'branch_minor_draft')
        needed = 'manager' if mode == 'rollback' else 'editor'
        _check_project_access(
            project_asset_service, uid, role_ids, project_id, needed
        )
        return invoke(
            lambda store, proc: CubeDesignSync(
                store, proc, _semantic_service_for_app(current_app)
            ).leave_accepted(
                design_id,
                mode=mode,
                actor_id=uid,
                target_version=body.get('target_version'),
                endpoint_id=body.get('endpoint_id'),
                target_engine=str(
                    body.get('target_engine') or 'postgresql'
                ),
                note=str(body.get('note') or ''),
            )
        )

    @api.route(
        '/cdeadmin/api/projects/<project_id>/designs/<design_id>'
        '/cube/materialization-plan',
        methods=['POST'],
    )
    @pga_login_required
    def cube_mat_plan(project_id: str, design_id: str):
        uid, role_ids = principal()
        _check_project_access(
            project_asset_service, uid, role_ids, project_id, 'viewer'
        )
        body = request.get_json(silent=True) or {}

        def _plan(store: DesignStore, _proc: StoreDDNProcess):
            design = store.get_design(
                design_id, version=body.get('desired_version')
            )
            candidate_parsed = ddn_to_semantic_model(
                design['version']['ddn_text']
            )
            active_model = None
            active_ver = body.get('base_version') or design.get(
                'active_version'
            )
            if (
                active_ver is not None
                and int(active_ver) != int(design['version']['version'])
            ):
                active_doc = store.get_design(
                    design_id, version=int(active_ver)
                )
                active_model = ddn_to_semantic_model(
                    active_doc['version']['ddn_text']
                )['model']
            return preview_cube_materialization_plan(
                active_model,
                candidate_parsed['model'],
                target_engine=str(
                    body.get('target_engine') or 'postgresql'
                ),
                element_ids=candidate_parsed['element_ids'],
            )

        return invoke(_plan)

    @api.route(
        '/cdeadmin/api/projects/<project_id>/designs/<design_id>'
        '/cube/export',
        methods=['GET', 'POST'],
    )
    @pga_login_required
    def cube_export_route(project_id: str, design_id: str):
        uid, role_ids = principal()
        _check_project_access(
            project_asset_service, uid, role_ids, project_id, 'viewer'
        )
        if request.method == 'GET':
            fmt = str(request.args.get('format') or 'sml')
            version = request.args.get('version', type=int)
            inc_ext = request.args.get(
                'include_custom_extensions', '1'
            ) not in ('0', 'false')
        else:
            body = request.get_json(silent=True) or {}
            fmt = str(body.get('format') or 'sml')
            ver_raw = body.get('version')
            version = int(ver_raw) if ver_raw is not None else None
            inc_ext = bool(body.get('include_custom_extensions', True))
        return invoke(
            lambda store, proc: CubeDesignSync(
                store, proc, _semantic_service_for_app(current_app)
            ).export_interchange(
                design_id,
                fmt=fmt,
                version=version,
                include_custom_extensions=inc_ext,
            )
        )

    @api.route(
        '/cdeadmin/api/projects/<project_id>/designs/<design_id>/bi/model',
        methods=['GET', 'POST'],
    )
    @pga_login_required
    def bi_model_route(project_id: str, design_id: str):
        uid, role_ids = principal()
        if request.method == 'GET':
            _check_project_access(
                project_asset_service, uid, role_ids, project_id, 'viewer'
            )
            version = request.args.get('version', type=int)

            def _read_bi(store: DesignStore, proc: StoreDDNProcess):
                design = store.get_design(design_id, version=version)
                sync = _bi_sync_for_app(current_app, store, proc)
                effects = sync.list_outward_effects(design_id)
                if design['kind'] == 'question':
                    parsed = ddn_to_question(design['version']['ddn_text'])
                    return {
                        'design': design,
                        'bi_kind': 'question',
                        'bi': parsed,
                        'outward_effects': effects,
                    }
                if design['kind'] == 'dashboard':
                    parsed = ddn_to_dashboard(design['version']['ddn_text'])
                    return {
                        'design': design,
                        'bi_kind': 'dashboard',
                        'bi': parsed,
                        'outward_effects': effects,
                    }
                raise DesignStoreError(
                    f'Design {design_id!r} is not a BI question or dashboard'
                )

            return invoke(_read_bi)

        _check_project_access(
            project_asset_service, uid, role_ids, project_id, 'editor'
        )
        body = request.get_json(silent=True) or {}

        def _save_bi(store: DesignStore, proc: StoreDDNProcess):
            design = store.get_design(design_id)
            sync = _bi_sync_for_app(current_app, store, proc)
            expected = int(
                body.get('expected_head_version') or design['head_version']
            )
            if design['kind'] == 'question':
                return sync.save_question(
                    design_id,
                    expected_head_version=expected,
                    actor_id=uid,
                    question=body.get('question'),
                    ddn_text=body.get('ddn_text'),
                    question_notes=str(body.get('question_notes') or ''),
                    pinned_positions=body.get('pinned_positions'),
                    status=str(body.get('status') or 'draft'),
                    note=str(body.get('note') or 'Updated BI question'),
                )
            if design['kind'] == 'dashboard':
                return sync.save_dashboard(
                    design_id,
                    expected_head_version=expected,
                    actor_id=uid,
                    dashboard=body.get('dashboard'),
                    ddn_text=body.get('ddn_text'),
                    dashboard_notes=str(body.get('dashboard_notes') or ''),
                    pinned_positions=body.get('pinned_positions'),
                    status=str(body.get('status') or 'draft'),
                    note=str(body.get('note') or 'Updated BI dashboard'),
                )
            raise DesignStoreError(
                f'Design {design_id!r} is not a BI question or dashboard'
            )

        return invoke(_save_bi)

    @api.route(
        '/cdeadmin/api/projects/<project_id>/designs/<design_id>'
        '/bi/sql-bridge',
        methods=['POST'],
    )
    @pga_login_required
    def bi_sql_bridge(project_id: str, design_id: str):
        uid, role_ids = principal()
        body = request.get_json(silent=True) or {}
        action = str(body.get('action') or 'compile_sql')
        needed = 'editor' if body.get('save_version') else 'viewer'
        _check_project_access(
            project_asset_service, uid, role_ids, project_id, needed
        )

        def _bridge(store: DesignStore, proc: StoreDDNProcess):
            design = store.get_design(
                design_id, version=body.get('version')
            )
            if action == 'compile_sql':
                q_model = body.get('question')
                if q_model is None:
                    q_model = ddn_to_question(
                        design['version']['ddn_text']
                    )['question']
                return compile_bi_question_sql(
                    q_model,
                    dialect=str(body.get('dialect') or 'sqlite'),
                    parameter_values=body.get('parameter_values'),
                )
            if action == 'query_ddn':
                from ..workspace.query_builder_ddn import (
                    build_query_builder_ddn,
                )
                from .bi_ddn import sbsql_to_sql_builder_model

                sbsql_in = body.get('sbsql')
                if sbsql_in is None:
                    q_model = body.get('question')
                    if q_model is None:
                        q_model = ddn_to_question(
                            design['version']['ddn_text']
                        )['question']
                    qspec = q_model.get('query') or {}
                    if qspec.get('kind') != 'sbsql':
                        raise DesignStoreError(
                            'Query SBN dataflow requires an SBsql question'
                        )
                    sbsql_in = qspec.get('sbsql')
                builder_model = sbsql_to_sql_builder_model(sbsql_in)
                card_map = {
                    str(j.get('alias') or ''): str(
                        j.get('cardinality') or 'undeclared'
                    )
                    for j in (sbsql_in.get('joins') or [])
                    if isinstance(j, dict) and j.get('alias')
                }
                return build_query_builder_ddn(
                    builder_model, join_cardinalities=card_map
                )
            if action == 'from_sql':
                mapped = sql_to_bi_question_model(
                    str(body.get('sql') or ''),
                    name=str(body.get('name') or design['title']),
                    endpoint_id=str(
                        body.get('endpoint_id') or 'default-endpoint'
                    ),
                    parameter_types=body.get('parameter_types'),
                )
                if body.get('save_version'):
                    saved = _bi_sync_for_app(
                        current_app, store, proc
                    ).save_question(
                        design_id,
                        expected_head_version=design['head_version'],
                        actor_id=uid,
                        question=mapped['question'],
                        note=str(
                            body.get('note')
                            or f"Imported SQL ({mapped['fidelity']} fidelity)"
                        ),
                    )
                    return {**mapped, 'saved': saved}
                return mapped
            if action == 'drill_context':
                d_model = body.get('dashboard')
                if d_model is None:
                    d_model = ddn_to_dashboard(
                        design['version']['ddn_text']
                    )['dashboard']
                return carry_drill_filter_context(
                    d_model,
                    card_id=str(body.get('card_id') or ''),
                    active_filters=body.get('active_filters'),
                    cross_filters=body.get('cross_filters'),
                    clicked_row=body.get('clicked_row'),
                )
            raise DesignStoreError(
                f'Unsupported BI SQL bridge action: {action!r}'
            )

        return invoke(_bridge)

    @api.route(
        '/cdeadmin/api/projects/<project_id>/designs/<design_id>'
        '/bi/outward-review',
        methods=['GET', 'POST'],
    )
    @pga_login_required
    def bi_outward_review(project_id: str, design_id: str):
        uid, role_ids = principal()
        if request.method == 'GET':
            _check_project_access(
                project_asset_service, uid, role_ids, project_id, 'viewer'
            )
            return invoke(
                lambda store, proc: _bi_sync_for_app(
                    current_app, store, proc
                ).list_outward_effects(design_id)
            )

        access = _check_project_access(
            project_asset_service, uid, role_ids, project_id, 'viewer'
        )
        has_perm = _ACCESS_RANK.get(access, 0) >= _ACCESS_RANK['manager']
        body = request.get_json(silent=True) or {}
        if body.get('has_scratchrobin_permission') is False:
            has_perm = False
        action = str(body.get('action') or 'review')

        def _review_or_mint(store: DesignStore, proc: StoreDDNProcess):
            sync = _bi_sync_for_app(current_app, store, proc)
            if action == 'mint_token':
                if not has_perm:
                    raise DesignStoreForbidden(
                        'Manager access is required to mint device tokens'
                    )
                token = sync.mint_device_token(
                    str(body.get('publication_id') or ''),
                    device_label=str(body.get('device_label') or 'kiosk'),
                    locked_filters=body.get('locked_filters'),
                    expires_at=body.get('expires_at'),
                )
                return {'device_token': token}
            pub_uid = body.get('publisher_user_id')
            return sync.review_outward_effect(
                design_id,
                effect_kind=str(body.get('effect_kind') or ''),
                enabled=bool(body.get('enabled', False)),
                config=body.get('config'),
                reviewer_id=uid,
                publisher_user_id=(
                    int(pub_uid) if pub_uid is not None else None
                ),
                authorized=has_perm,
                actor_kind=str(body.get('actor_kind') or 'human'),
            )

        return invoke(_review_or_mint)

    @api.route(
        '/cdeadmin/api/projects/<project_id>/designs/<design_id>'
        '/bi/action-review',
        methods=['POST'],
    )
    @pga_login_required
    def bi_action_review_route(project_id: str, design_id: str):
        uid, role_ids = principal()
        _check_project_access(
            project_asset_service, uid, role_ids, project_id, 'editor'
        )
        body = request.get_json(silent=True) or {}
        auth_header = request.headers.get('Authorization') or ''
        bearer_tok = (
            auth_header[7:].strip()
            if auth_header.lower().startswith('bearer ')
            else None
        )
        dev_tok = body.get('device_token') or bearer_tok

        def _submit_action(store: DesignStore, proc: StoreDDNProcess):
            from pgadmin.cdeadmin.operations import OperationBus

            bus = current_app.extensions.get('cdeadmin_operation_bus')
            if bus is None:
                bus = OperationBus()
                current_app.extensions['cdeadmin_operation_bus'] = bus
            ver_raw = body.get('version')
            return _bi_sync_for_app(
                current_app, store, proc
            ).prepare_action_button_review(
                design_id,
                action_button_id=str(body.get('action_button_id') or ''),
                parameter_values=body.get('parameter_values'),
                prompt_values=body.get('prompt_values'),
                active_filters=body.get('active_filters'),
                selected_row=body.get('selected_row'),
                actor_id=uid,
                actor_kind=str(body.get('actor_kind') or 'human'),
                device_token=dev_tok,
                version=int(ver_raw) if ver_raw is not None else None,
                dialect=str(body.get('dialect') or 'postgresql'),
                operation_bus=bus,
                approvers=tuple(body.get('approvers') or ()),
                idempotency_key=body.get('idempotency_key'),
                dry_run=bool(body.get('dry_run', False)),
            )

        return invoke(_submit_action)

    @api.route(
        '/cdeadmin/api/projects/<project_id>/designs/<design_id>'
        '/bi/collector-panel',
        methods=['GET', 'POST'],
    )
    @pga_login_required
    def bi_collector_panel_route(project_id: str, design_id: str):
        uid, role_ids = principal()
        _check_project_access(
            project_asset_service, uid, role_ids, project_id, 'viewer'
        )
        if request.method == 'GET':
            card_id = str(request.args.get('card_id') or '')
            version = request.args.get('version', type=int)
            now_iso = request.args.get('now_iso') or None
        else:
            body = request.get_json(silent=True) or {}
            card_id = str(body.get('card_id') or '')
            ver_raw = body.get('version')
            version = int(ver_raw) if ver_raw is not None else None
            now_iso = body.get('now_iso') or None
        return invoke(
            lambda store, proc: _bi_sync_for_app(
                current_app, store, proc
            ).read_collector_metric_panel(
                design_id,
                card_id=card_id,
                actor_id=uid,
                version=version,
                app=current_app,
                now_iso=now_iso,
            )
        )

    @api.route(
        '/cdeadmin/api/projects/<project_id>/bi/ai-draft',
        methods=['POST'],
    )
    @pga_login_required
    def bi_ai_draft(project_id: str):
        uid, role_ids = principal()
        _check_project_access(
            project_asset_service, uid, role_ids, project_id, 'editor'
        )
        body = request.get_json(silent=True) or {}
        return invoke(
            lambda store, proc: _bi_sync_for_app(
                current_app, store, proc
            ).propose_ai_draft(
                project_id=project_id,
                prompt=str(body.get('prompt') or ''),
                actor_id=uid,
                endpoint_id=str(
                    body.get('endpoint_id') or 'default-endpoint'
                ),
                schema_hint=body.get('schema_hint'),
                target_design_id=body.get('target_design_id'),
                byok_api_key=body.get('byok_api_key'),
            )
        )

    @api.route(
        '/cdeadmin/api/bi-server/dashboards/<publication_id>',
        methods=['GET'],
    )
    @csrf_exempt
    def bi_dashboard_server_view(publication_id: str):
        auth_header = request.headers.get('Authorization') or ''
        token = ''
        if auth_header.lower().startswith('bearer '):
            token = auth_header[7:].strip()
        if not token:
            token = str(request.args.get('token') or '').strip()
        raw_filters = request.args.get('filters')
        req_filters: dict[str, Any] = {}
        if raw_filters:
            try:
                parsed_f = json.loads(raw_filters)
                if isinstance(parsed_f, dict):
                    req_filters = parsed_f
            except ValueError as exc:
                return (
                    jsonify(
                        success=0,
                        errormsg=f'Invalid filters query JSON: {exc}',
                    ),
                    400,
                )
        view_id = request.args.get('view') or None
        return invoke(
            lambda store, proc: _bi_sync_for_app(
                current_app, store, proc
            ).render_dashboard_server_view(
                publication_id,
                device_token=token,
                requested_filters=req_filters,
                view_id=view_id,
            )
        )

    @api.route(
        '/cdeadmin/api/ui/descriptor-forms',
        methods=['GET'],
    )
    @pga_login_required
    def ui_descriptor_forms_list():
        engine_filter = (request.args.get('engine') or '').strip().lower()
        return invoke(
            lambda _store, _proc: [
                item
                for item in list_available_descriptor_forms()
                if not engine_filter or item['engine'].lower() == engine_filter
            ]
        )

    @api.route(
        '/cdeadmin/api/projects/<project_id>/designs/<design_id>'
        '/screen-mesh/model',
        methods=['GET', 'POST'],
    )
    @pga_login_required
    def screen_mesh_model_route(project_id: str, design_id: str):
        uid, role_ids = principal()
        if request.method == 'GET':
            _check_project_access(
                project_asset_service, uid, role_ids, project_id, 'viewer'
            )
            version = request.args.get('version', type=int)
            return invoke(
                lambda store, proc: ScreenMeshSync(
                    store, proc
                ).get_screen_mesh(design_id, version=version)
            )

        _check_project_access(
            project_asset_service, uid, role_ids, project_id, 'editor'
        )
        body = request.get_json(silent=True) or {}

        def _save_mesh(store: DesignStore, proc: StoreDDNProcess):
            design = store.get_design(design_id)
            expected = int(
                body.get('expected_head_version') or design['head_version']
            )
            return ScreenMeshSync(store, proc).save_screen_mesh(
                design_id,
                expected_head_version=expected,
                actor_id=uid,
                mesh=body.get('mesh'),
                ddn_text=body.get('ddn_text'),
                pinned_positions=body.get('pinned_positions'),
                status=str(body.get('status') or 'draft'),
                note=str(body.get('note') or 'Updated Screen Mesh'),
            )

        return invoke(_save_mesh)

    @api.route(
        '/cdeadmin/api/projects/<project_id>/designs/<design_id>'
        '/screen-mesh/screenshot',
        methods=['POST'],
    )
    @pga_login_required
    def screen_mesh_screenshot_route(project_id: str, design_id: str):
        uid, role_ids = principal()
        _check_project_access(
            project_asset_service, uid, role_ids, project_id, 'editor'
        )
        screen_id: str | None = None
        note = 'Attached screenshot to Screen Mesh'
        if request.files and 'file' in request.files:
            uploaded = request.files['file']
            raw_bytes = uploaded.read()
            media_type = uploaded.mimetype or 'image/png'
            screen_id = request.form.get('screen_id') or None
            note = request.form.get('note') or note
        else:
            body = request.get_json(silent=True) or {}
            b64 = str(body.get('image_base64') or '').strip()
            if ',' in b64 and b64.startswith('data:'):
                header, b64 = b64.split(',', 1)
                media_type = (
                    header.split(';')[0][5:] or 'image/png'
                )
            else:
                media_type = str(body.get('media_type') or 'image/png')
            if not b64:
                return (
                    jsonify(
                        success=0,
                        errormsg='Screenshot upload requires file or base64',
                    ),
                    400,
                )
            raw_bytes = base64.b64decode(b64)
            screen_id = body.get('screen_id') or None
            note = str(body.get('note') or note)

        return invoke(
            lambda store, proc: ScreenMeshSync(store, proc).attach_screenshot(
                design_id,
                actor_id=uid,
                data=raw_bytes,
                media_type=media_type,
                screen_id=screen_id,
                note=note,
            )
        )

    @api.route(
        '/cdeadmin/api/projects/<project_id>/designs/<design_id>'
        '/screen-mesh/redact',
        methods=['POST'],
    )
    @pga_login_required
    def screen_mesh_redact_route(project_id: str, design_id: str):
        uid, role_ids = principal()
        _check_project_access(
            project_asset_service, uid, role_ids, project_id, 'editor'
        )
        body = request.get_json(silent=True) or {}
        regions = list(body.get('regions') or [])
        return invoke(
            lambda store, proc: ScreenMeshSync(store, proc).redact_screenshot(
                design_id,
                actor_id=uid,
                regions=regions,
                screen_id=body.get('screen_id') or None,
                note=str(
                    body.get('note') or 'Redacted sensitive screenshot regions'
                ),
            )
        )

    @api.route(
        '/cdeadmin/api/projects/<project_id>/designs/<design_id>'
        '/blobs/<sha256>',
        methods=['GET'],
    )
    @csrf_exempt
    @pga_login_required
    def design_blob_get_route(
        project_id: str, design_id: str, sha256: str
    ):
        uid, role_ids = principal()
        _check_project_access(
            project_asset_service, uid, role_ids, project_id, 'viewer'
        )
        store = store_for_app(current_app)
        try:
            store.get_design(design_id)
            blob = store.get_blob(sha256)
        except DesignStoreError as exc:
            return jsonify(success=0, errormsg=str(exc)), exc.status_code
        resp = Response(blob['bytes'], mimetype=blob['media_type'])
        resp.headers['Cache-Control'] = 'no-store'
        return resp

    @api.route(
        '/cdeadmin/api/projects/<project_id>/screen-mesh/usage',
        methods=['GET'],
    )
    @pga_login_required
    def screen_mesh_usage_route(project_id: str):
        uid, role_ids = principal()
        _check_project_access(
            project_asset_service, uid, role_ids, project_id, 'viewer'
        )
        target_ref = request.args.get('target_ref') or None
        target_kind = request.args.get('target_kind') or None
        include_suspect = request.args.get('include_suspect', '1') not in (
            '0',
            'false',
        )
        return invoke(
            lambda store, proc: ScreenMeshSync(store, proc).query_usage(
                project_id=project_id,
                target_ref=target_ref,
                target_kind=target_kind,
                include_suspect=include_suspect,
            )
        )

    @api.route(
        '/cdeadmin/api/projects/<project_id>/where-used',
        methods=['GET'],
    )
    @pga_login_required
    def cross_design_where_used_route(project_id: str):
        uid, role_ids = principal()
        _check_project_access(
            project_asset_service, uid, role_ids, project_id, 'viewer'
        )
        from .where_used import query_cross_design_usage

        target_ref = request.args.get('target_ref') or None
        target_kind = request.args.get('target_kind') or None
        design_id = request.args.get('design_id') or None
        include_suspect = request.args.get('include_suspect', '1') not in (
            '0',
            'false',
        )
        return invoke(
            lambda store, _proc: query_cross_design_usage(
                store,
                project_id,
                target_ref=target_ref,
                target_kind=target_kind,
                design_id=design_id,
                include_suspect=include_suspect,
            )
        )

    @api.route(
        '/cdeadmin/api/projects/<project_id>/designs/<design_id>/diff',
        methods=['POST'],
    )
    @pga_login_required
    def design_versions_diff_route(project_id: str, design_id: str):
        uid, role_ids = principal()
        _check_project_access(
            project_asset_service, uid, role_ids, project_id, 'viewer'
        )
        from .where_used import diff_design_versions

        body = request.get_json(silent=True) or {}
        base_v = int(body.get('base_version') or 1)
        target_v = int(body.get('target_version') or 1)
        return invoke(
            lambda store, _proc: diff_design_versions(
                store, design_id, base_v, target_v
            )
        )

    @api.route(
        '/cdeadmin/api/projects/<project_id>/erd/import',
        methods=['POST'],
    )
    @pga_login_required
    def erd_external_import_route(project_id: str):
        uid, role_ids = principal()
        _check_project_access(
            project_asset_service, uid, role_ids, project_id, 'editor'
        )
        from .erd_extensions import import_erd_external

        body = request.get_json(silent=True) or {}
        return invoke(
            lambda store, proc: import_erd_external(
                store,
                proc,
                project_id=project_id,
                actor_id=uid,
                payload=body,
                app=current_app,
            )
        )

    @api.route(
        '/cdeadmin/api/projects/<project_id>/designs/<design_id>/erd/elements',
        methods=['GET', 'POST'],
    )
    @pga_login_required
    def erd_elements_route(project_id: str, design_id: str):
        uid, role_ids = principal()
        if request.method == 'GET':
            _check_project_access(
                project_asset_service, uid, role_ids, project_id, 'viewer'
            )
            from .erd_extensions import inspect_erd_elements

            version = request.args.get('version', type=int)
            return invoke(
                lambda store, _proc: inspect_erd_elements(
                    store, design_id=design_id, version=version
                )
            )
        _check_project_access(
            project_asset_service, uid, role_ids, project_id, 'editor'
        )
        from .erd_extensions import mutate_erd_elements

        body = request.get_json(silent=True) or {}
        return invoke(
            lambda store, proc: mutate_erd_elements(
                store,
                proc,
                design_id=design_id,
                actor_id=uid,
                payload=body,
            )
        )

    @api.route(
        '/cdeadmin/api/projects/<project_id>/designs/<design_id>'
        '/erd/promote-whiteboard',
        methods=['POST'],
    )
    @pga_login_required
    def erd_promote_whiteboard_route(project_id: str, design_id: str):
        uid, role_ids = principal()
        _check_project_access(
            project_asset_service, uid, role_ids, project_id, 'editor'
        )
        from .erd_extensions import promote_whiteboard_to_design

        body = request.get_json(silent=True) or {}
        return invoke(
            lambda store, proc: promote_whiteboard_to_design(
                store,
                proc,
                design_id=design_id,
                actor_id=uid,
                payload=body,
                app=current_app,
            )
        )

    @api.route(
        '/cdeadmin/api/projects/<project_id>/designs/<design_id>/erd/standards',
        methods=['POST'],
    )
    @pga_login_required
    def erd_standards_route(project_id: str, design_id: str):
        uid, role_ids = principal()
        body = request.get_json(silent=True) or {}
        needed = (
            'editor'
            if body.get('action') in ('apply_fixes', 'save_waivers')
            else 'viewer'
        )
        _check_project_access(
            project_asset_service, uid, role_ids, project_id, needed
        )
        from .erd_extensions import evaluate_or_apply_erd_standards

        return invoke(
            lambda store, proc: evaluate_or_apply_erd_standards(
                store,
                proc,
                design_id=design_id,
                actor_id=uid,
                payload=body,
            )
        )

    DOCUMENT_TYPE = 'cdeadmin.markdown-document.v1'

    def _project_documents(uid, role_ids, project_id, with_text=False):
        """The project's Markdown documents as ``{asset_id, name, path, text?}`` (none when there is no project service)."""
        if project_asset_service is None:
            return []
        try:
            assets = project_asset_service.project_state(uid, role_ids, project_id).get('assets') or []
        except Exception:  # noqa: BLE001 - a project that is not registered has no documents
            return []
        found = []
        for asset in [a for a in assets if a.get('asset_type') == DOCUMENT_TYPE][:200]:
            item = {'asset_id': asset['asset_id'], 'name': asset['name'], 'path': asset.get('path')}
            if with_text:
                item['text'] = project_asset_service.get_asset(uid, role_ids, project_id, asset['asset_id'])['content']['text']
            found.append(item)
        return found

    def _targets(store, uid, role_ids, project_id):
        from . import data_dictionary as dd
        from .documents import Targets
        designs = store.list_designs(project_id=project_id)
        return Targets(designs=designs, documents=_project_documents(uid, role_ids, project_id), project_id=project_id,
                       dictionary=lambda design_id: dd.read_dictionary(store, design_id=design_id)['rows'])

    @api.route('/cdeadmin/api/projects/<project_id>/documents/preview', methods=['POST'])
    @pga_login_required
    def documents_preview(project_id: str):
        """A Markdown text as blocks with every ``[[kind:name]]`` link resolved or broken (DP-DOC-04, DP-D23). Reads only; stores nothing."""
        uid, role_ids = principal()
        _check_project_access(project_asset_service, uid, role_ids, project_id, 'viewer')
        body = request.get_json(silent=True) or {}
        text = body.get('text')
        if not isinstance(text, str) or len(text.encode('utf-8')) > 512 * 1024:
            return jsonify(success=0, errormsg='Give the text of a document of at most 512 KiB.'), 400
        from .documents import preview
        return invoke(lambda store, _proc: preview(text, _targets(store, uid, role_ids, project_id)))

    @api.route('/cdeadmin/api/projects/<project_id>/documents/publish', methods=['POST'])
    @pga_login_required
    def documents_publish(project_id: str):
        """A document, or a model's data dictionary, written as PDF, Word, ODT, HTML or Markdown by the Reporting writers (DP-DOC-05). The file comes back as base64."""
        uid, role_ids = principal()
        _check_project_access(project_asset_service, uid, role_ids, project_id, 'viewer')
        body = request.get_json(silent=True) or {}
        from . import data_dictionary as dd
        from . import documents as docs

        def _publish(store, _proc):
            import base64
            author = str(body.get('author') or '')[:80] or None
            if body.get('design_id'):
                read = dd.read_dictionary(store, design_id=str(body['design_id']))
                document, name = docs.dictionary_document(read, author=author), 'data-dictionary-%s' % read['title']
            else:
                asset = str(body.get('document_id') or '')
                found = next((d for d in _project_documents(uid, role_ids, project_id, with_text=True) if d['asset_id'] == asset), None)
                if found is None:
                    raise docs.DocumentRefused('That document was not found in this project.')
                targets = _targets(store, uid, role_ids, project_id)
                blocks = docs.parse(found['text'])
                document, name = docs.to_report_document(found['name'], blocks, docs.resolve(docs.refs_of(blocks), targets), author=author), found['name']
            done = docs.publish(document, str(body.get('format') or ''), filename=name)
            return {'filename': done['filename'], 'content_type': done['content_type'], 'size': len(done['data']), 'data_base64': base64.b64encode(done['data']).decode('ascii')}

        return invoke(_publish)

    @api.route('/cdeadmin/api/projects/<project_id>/documents/search', methods=['POST'])
    @pga_login_required
    def documents_search(project_id: str):
        """Documents and data dictionary descriptions that contain the words (DP-DOC-07)."""
        uid, role_ids = principal()
        _check_project_access(project_asset_service, uid, role_ids, project_id, 'viewer')
        body = request.get_json(silent=True) or {}
        from . import data_dictionary as dd
        from . import documents as docs

        def _search(store, _proc):
            models = [{'design_id': d['id'], 'title': d.get('title') or d.get('key'), 'rows': dd.read_dictionary(store, design_id=d['id'])['rows']}
                      for d in store.list_designs(project_id=project_id, kind='erd')[:100]]
            return {'results': docs.search(str(body.get('q') or ''), _project_documents(uid, role_ids, project_id, with_text=True), models)}

        return invoke(_search)

    @api.route(
        '/cdeadmin/api/projects/<project_id>/designs/<design_id>/erd/dictionary',
        methods=['POST'],
    )
    @pga_login_required
    def erd_dictionary_route(project_id: str, design_id: str):
        """The data dictionary of a model (DP-DOC-01, 02, 06): read it, set descriptions, owners and sensitivity, see the differences with a catalogue snapshot
        and a plan of native comments, and queue that plan for review. Nothing is written to a database here."""
        uid, role_ids = principal()
        body = request.get_json(silent=True) or {}
        action = str(body.get('action') or 'read')
        needed = 'editor' if action in ('save', 'submit_review') else 'viewer'
        _check_project_access(
            project_asset_service, uid, role_ids, project_id, needed
        )
        from . import data_dictionary as dd

        def _work(store: DesignStore, proc: StoreDDNProcess):
            version = int(body['version']) if body.get('version') else None
            if action == 'read':
                return dd.read_dictionary(store, design_id=design_id, version=version)
            if action == 'save':
                return dd.save_entries(store, proc, design_id=design_id, actor_id=uid, entries=body.get('entries'),
                                       expected_head_version=int(body['expected_head_version']) if body.get('expected_head_version') else None,
                                       note=str(body['note']) if body.get('note') else None)
            if action == 'history':
                return dd.history(store, design_id=design_id, element_id=str(body.get('element_id') or ''))
            read = dd.read_dictionary(store, design_id=design_id, version=version)
            if action == 'compare':
                return {**dd.compare(read['rows'], body.get('catalog_tables')), 'version': read['version']}
            if action in ('plan', 'submit_review'):
                plan = dd.comment_plan(read['rows'], str(body.get('target_engine') or ''), body.get('catalog_tables'), only_ids=body.get('element_ids'))
                if action == 'plan':
                    return {**plan, 'version': read['version']}
                design = store.get_design(design_id, version=version)
                return dd.submit_comment_plan(plan, design_id=design_id, design_key=design['key'], version=read['version'], actor_id=uid,
                                              endpoint_id=str(body.get('endpoint_id') or 'env-dev'), app=current_app, approvers=body.get('approvers'),
                                              idempotency_key=body.get('idempotency_key'))
            raise dd.DictionaryError('Unsupported dictionary action: %s.' % action)

        return invoke(_work)

    @api.route(
        '/cdeadmin/api/projects/<project_id>/designs/<design_id>/erd/deploy',
        methods=['POST'],
    )
    @pga_login_required
    def erd_deploy_route(project_id: str, design_id: str):
        uid, role_ids = principal()
        body = request.get_json(silent=True) or {}
        needed = (
            'editor'
            if body.get('action')
            in ('submit_review', 'record_environment_deployment')
            else 'viewer'
        )
        _check_project_access(
            project_asset_service, uid, role_ids, project_id, needed
        )
        from .erd_extensions import plan_or_submit_erd_deployment

        return invoke(
            lambda store, proc: plan_or_submit_erd_deployment(
                store,
                proc,
                design_id=design_id,
                actor_id=uid,
                payload=body,
                app=current_app,
            )
        )

    @api.route(
        '/cdeadmin/api/projects/<project_id>/designs/<design_id>'
        '/cube/check-connection',
        methods=['POST'],
    )
    @pga_login_required
    def cube_check_connection_route(project_id: str, design_id: str):
        uid, role_ids = principal()
        _check_project_access(
            project_asset_service, uid, role_ids, project_id, 'viewer'
        )
        from .cube_extensions import check_cube_against_connection

        body = request.get_json(silent=True) or {}
        return invoke(
            lambda store, _proc: check_cube_against_connection(
                store,
                design_id=design_id,
                actor_id=uid,
                payload=body,
                app=current_app,
            )
        )

    @api.route(
        '/cdeadmin/api/projects/<project_id>/designs/<design_id>'
        '/cube/reduce-aggregations',
        methods=['POST'],
    )
    @pga_login_required
    def cube_reduce_aggregations_route(project_id: str, design_id: str):
        uid, role_ids = principal()
        body = request.get_json(silent=True) or {}
        needed = 'editor' if body.get('save_version') else 'viewer'
        _check_project_access(
            project_asset_service, uid, role_ids, project_id, needed
        )
        from .cube_extensions import reduce_cube_aggregations

        return invoke(
            lambda store, proc: reduce_cube_aggregations(
                store,
                proc,
                design_id=design_id,
                actor_id=uid,
                payload=body,
                semantic_service=_semantic_service_for_app(current_app),
            )
        )

    @api.route(
        '/cdeadmin/api/projects/<project_id>/designs/<design_id>'
        '/cube/try-query',
        methods=['POST'],
    )
    @pga_login_required
    def cube_try_query_route(project_id: str, design_id: str):
        uid, role_ids = principal()
        _check_project_access(
            project_asset_service, uid, role_ids, project_id, 'viewer'
        )
        from .cube_extensions import execute_cube_try_query

        body = request.get_json(silent=True) or {}
        return invoke(
            lambda store, _proc: execute_cube_try_query(
                store,
                design_id=design_id,
                actor_id=uid,
                payload=body,
                app=current_app,
            )
        )

    @api.route(
        '/cdeadmin/api/projects/<project_id>/cube/ai-draft',
        methods=['POST'],
    )
    @pga_login_required
    def cube_ai_draft_route(project_id: str):
        uid, role_ids = principal()
        _check_project_access(
            project_asset_service, uid, role_ids, project_id, 'editor'
        )
        from .cube_extensions import propose_cube_ai_draft

        body = request.get_json(silent=True) or {}
        return invoke(
            lambda store, _proc: propose_cube_ai_draft(
                store,
                project_id=project_id,
                actor_id=uid,
                payload=body,
                app=current_app,
            )
        )

    @api.route(
        '/cdeadmin/api/projects/<project_id>/designs/<design_id>/bi/devices',
        methods=['GET', 'POST'],
    )
    @pga_login_required
    def bi_devices_route(project_id: str, design_id: str):
        uid, role_ids = principal()
        access = _check_project_access(
            project_asset_service, uid, role_ids, project_id, 'viewer'
        )
        has_perm = _ACCESS_RANK.get(access, 0) >= _ACCESS_RANK['manager']
        body = request.get_json(silent=True) or {}
        if body.get('has_scratchrobin_permission') is False:
            has_perm = False
        from .bi_extensions import manage_bi_device_tokens

        return invoke(
            lambda store, proc: manage_bi_device_tokens(
                store,
                proc,
                design_id=design_id,
                actor_id=uid,
                method=request.method,
                payload=body,
                authorized=has_perm,
                app=current_app,
            )
        )

    @api.route(
        '/cdeadmin/designs/kiosk/<publication_id>',
        methods=['GET'],
    )
    @csrf_exempt
    def bi_kiosk_html_route(publication_id: str):
        from .bi_extensions import render_bi_kiosk_html_response

        store = store_for_app(current_app)
        proc = process_for_app(current_app)
        html_body, status_code, content_type = render_bi_kiosk_html_response(
            store,
            proc,
            publication_id=publication_id,
            query_args=request.args,
            headers=request.headers,
            app=current_app,
        )
        resp = Response(html_body, status=status_code, mimetype=content_type)
        resp.headers['Cache-Control'] = 'no-store'
        return resp

    @api.route(
        '/cdeadmin/api/projects/<project_id>/designs/<design_id>'
        '/screen-mesh/trace',
        methods=['POST'],
    )
    @pga_login_required
    def screen_mesh_trace_route(project_id: str, design_id: str):
        uid, role_ids = principal()
        _check_project_access(
            project_asset_service, uid, role_ids, project_id, 'editor'
        )
        from .screen_mesh_extensions import trace_screenshot_regions_to_mesh

        body = request.get_json(silent=True) or {}
        return invoke(
            lambda store, proc: trace_screenshot_regions_to_mesh(
                store,
                proc,
                design_id=design_id,
                actor_id=uid,
                payload=body,
            )
        )

    @api.route(
        '/cdeadmin/api/projects/<project_id>/designs/<design_id>'
        '/screen-mesh/field-spec',
        methods=['GET', 'POST'],
    )
    @pga_login_required
    def screen_mesh_field_spec_route(project_id: str, design_id: str):
        uid, role_ids = principal()
        _check_project_access(
            project_asset_service, uid, role_ids, project_id, 'viewer'
        )
        from .screen_mesh_extensions import build_screen_mesh_field_spec

        body = (
            {
                'format': request.args.get('format') or 'json',
                'version': request.args.get('version', type=int),
            }
            if request.method == 'GET'
            else (request.get_json(silent=True) or {})
        )
        return invoke(
            lambda store, proc: build_screen_mesh_field_spec(
                store,
                proc,
                design_id=design_id,
                payload=body,
                app=current_app,
            )
        )

    @api.route(
        '/cdeadmin/api/projects/<project_id>/designs/<design_id>'
        '/screen-mesh/compare-screenshot',
        methods=['POST'],
    )
    @pga_login_required
    def screen_mesh_compare_screenshot_route(project_id: str, design_id: str):
        uid, role_ids = principal()
        body = request.get_json(silent=True) or {}
        needed = 'editor' if body.get('replace_screenshot') else 'viewer'
        _check_project_access(
            project_asset_service, uid, role_ids, project_id, needed
        )
        from .screen_mesh_extensions import compare_screen_mesh_screenshots

        return invoke(
            lambda store, proc: compare_screen_mesh_screenshots(
                store,
                proc,
                design_id=design_id,
                actor_id=uid,
                payload=body,
            )
        )

    @api.route('/cdeadmin/api/designs', methods=['GET'])
    @pga_login_required
    def list_all_accessible_designs():
        uid, role_ids = principal()
        kind = request.args.get('kind') or None
        accessible_ids: set[str] | None = None
        if project_asset_service is not None:
            try:
                projs = project_asset_service.list_projects(uid, role_ids)
                accessible_ids = {p['project_id'] for p in projs}
            except Exception:
                accessible_ids = None

        def _fetch(store: DesignStore, _proc: StoreDDNProcess):
            all_items = store.list_designs(project_id=None, kind=kind)
            if accessible_ids is not None:
                return [
                    it for it in all_items if it['project_id'] in accessible_ids
                ]
            return all_items

        return invoke(_fetch)

    @api.route(
        '/cdeadmin/api/projects/<project_id>/designs/<design_id>/tiles',
        methods=['GET'],
    )
    @pga_login_required
    def design_spatial_tiles(project_id: str, design_id: str):
        uid, role_ids = principal()
        _check_project_access(
            project_asset_service, uid, role_ids, project_id, 'viewer'
        )
        version = request.args.get('version', type=int)
        view_id = request.args.get('view') or None
        tile_size = request.args.get('tile_size', default=1024, type=int)
        raw_coords = request.args.get('coords') or ''
        coords = (
            [c.strip() for c in raw_coords.split(',') if c.strip()]
            if raw_coords.strip()
            else None
        )
        from .studio_scene_engine import compile_studio_scene, slice_scene_response

        def _load_tiles(store: DesignStore, _proc: StoreDDNProcess):
            design = store.get_design(design_id, version=version)
            ddn_text = design['version']['ddn_text']
            scene = compile_studio_scene(
                ddn_text, view_id=view_id, tile_size=tile_size,
                review=design['version'].get('status') == 'in_review',
            )
            return slice_scene_response(scene, coords=coords)

        return invoke(_load_tiles)

    @api.route(
        '/cdeadmin/api/projects/<project_id>/designs/<design_id>/svg',
        methods=['GET'],
    )
    @pga_login_required
    def design_host_svg(project_id: str, design_id: str):
        uid, role_ids = principal()
        _check_project_access(
            project_asset_service, uid, role_ids, project_id, 'viewer'
        )
        version = request.args.get('version', type=int)
        view_id = request.args.get('view') or None
        from .studio_scene_engine import compile_studio_scene, render_scene_to_svg

        def _make_svg(store: DesignStore, _proc: StoreDDNProcess):
            design = store.get_design(design_id, version=version)
            scene = compile_studio_scene(
                design['version']['ddn_text'], view_id=view_id,
                review=design['version'].get('status') == 'in_review',
            )
            return {'svg': render_scene_to_svg(scene), 'view_id': scene['view_id']}

        return invoke(_make_svg)

    @api.route('/cdeadmin/api/ddn/scene', methods=['POST'])
    @csrf_exempt
    @pga_login_required
    def adhoc_ddn_scene():
        # Intent: draw SBN text the caller holds (an unsaved workspace). It reads nothing from the store and writes nothing, so it needs no project access; it is
        # exempt from the CSRF token because it changes nothing and its answer cannot be read cross-site. The size is capped, since compiling costs CPU.
        if (request.content_length or 0) > 4 * 1024 * 1024:
            return jsonify(success=0, errormsg='That SBN workspace is larger than 4 MiB.'), 413
        body = request.get_json(silent=True) or {}
        from .ddn_elements import workspace_to_ddn_text
        from .studio_scene_engine import (
            compile_studio_scene,
            render_scene_to_svg,
            slice_scene_response,
        )

        raw_input = body.get('workspace') or body.get('ddn_text') or ''
        if isinstance(raw_input, dict) and 'files' not in raw_input:
            raw_input = {'files': raw_input}
        elif not raw_input and isinstance(body.get('files'), dict):
            raw_input = {
                'format': 'ddn-source-workspace@1',
                'files': body['files'],
                'entry': body.get('entry') or next(iter(body['files']), 'model.ddn'),
                'view': body.get('view_id') or body.get('view'),
            }

        def _compile(_store: DesignStore, _proc: StoreDDNProcess):
            inferred_view = body.get('view_id') or body.get('view')
            if isinstance(raw_input, str) and raw_input:
                ddn_text = raw_input
            elif isinstance(raw_input, dict) and isinstance(raw_input.get('files'), dict):
                files_map = raw_input['files']
                if not files_map:
                    raise DesignStoreError('SBN files map must not be empty')
                entry_name = (
                    raw_input.get('entry')
                    or body.get('entry')
                    or next(iter(files_map))
                )
                ddn_text = str(files_map.get(entry_name) or next(iter(files_map.values())) or '')
                inferred_view = inferred_view or raw_input.get('view')
            else:
                ddn_text, _ent, inferred_view = workspace_to_ddn_text(raw_input)
            view_id = body.get('view_id') or body.get('view') or inferred_view
            tile_size = int(body.get('tile_size') or 1024)
            raw_coords = body.get('coords')
            if isinstance(raw_coords, str) and raw_coords.strip():
                coords_list = [c.strip() for c in raw_coords.split(',') if c.strip()]
            elif isinstance(raw_coords, list):
                coords_list = [str(c).strip() for c in raw_coords if str(c).strip()]
            else:
                coords_list = None
            scene = compile_studio_scene(
                ddn_text,
                view_id=view_id,
                pinned_positions=body.get('pinned_positions'),
                tile_size=tile_size,
            )
            resp = slice_scene_response(scene, coords=coords_list)
            if body.get('include_svg'):
                resp['svg'] = render_scene_to_svg(scene)
            return resp

        return invoke(_compile)

    from .library_routes import add_library_routes

    add_library_routes(
        api,
        request=request,
        login_required=pga_login_required,
        principal=principal,
        check_access=lambda uid, roles, project_id, needed: _check_project_access(
            project_asset_service, uid, roles, project_id, needed
        ),
        invoke=invoke,
    )

    from .result_routes import add_result_routes

    def is_administrator() -> bool:
        import config
        if not getattr(config, 'SERVER_MODE', True):
            return True  # desktop mode: the one user administers
        has_role = getattr(current_user, 'has_role', None)
        return bool(has_role and has_role('Administrator'))

    add_result_routes(
        api,
        request=request,
        current_app=current_app,
        login_required=pga_login_required,
        principal=principal,
        is_administrator=is_administrator,
        invoke=invoke,
    )

    app.register_blueprint(api)
