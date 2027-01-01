##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""HTTP routes of the BI job layer: ``/cdeadmin/api/bi/jobs`` (docs/ANALYTICS_JOB_MODEL.md).

Every route needs a signed-in user and works only on that user's own jobs.  Catalog, preview and refresh run over the
user's own connection through the workspace service, so no route ever handles a credential.  Responses are
``{success: 1, data}`` or ``{success: 0, errormsg}``, like the design store.
"""

from __future__ import annotations

import json
import os
from typing import Any

from . import statuses as st
from .cache_engine import CacheEngine, cache_id_for
from .errors import BIJobError, NotPermitted
from .local_store import LocalBiStore
from .library import BIJobLibrary
from .service import BIJobService, JobConflict, JobFrozen, JobNotFound

from .result_cache import DEFAULT_TTL, ResultCache, make_key

PREFIX = '/cdeadmin/api/bi/jobs'
RESULTS = ResultCache()                   # the display results of this process; a refresh or a write drops a job's entries
STORE_KEY = 'cdeadmin_bi_local_store'
SERVICE_KEY = 'cdeadmin_bi_job_service'


def local_store_path(app) -> str:
    explicit = os.environ.get('CDEADMIN_BI_LOCAL_PATH') or app.config.get('CDEADMIN_BI_LOCAL_PATH')
    if explicit:
        return str(explicit)
    data_dir = app.config.get('DATA_DIR') or os.path.expanduser('~/.cdeadmin')
    return os.path.join(str(data_dir), 'bi_local.fdb')


def store_for_app(app) -> LocalBiStore:
    store = app.extensions.get(STORE_KEY)
    if store is None:
        store = app.extensions[STORE_KEY] = LocalBiStore(local_store_path(app))
    return store


def project_level_for(app):
    """``(project key, user id) -> that user's access level to the project`` (viewer, editor, manager, owner) or None, for any user."""
    def level(project_key, user_id):
        from pgadmin.model import User
        from pgadmin.cdeadmin.workspace.assets import service_for_app as assets_for_app
        user = User.query.filter_by(id=user_id).first()
        if user is None:
            return None
        _, found = assets_for_app(app).repository.accessible_project(user.id, tuple(role.id for role in user.roles), project_key)
        return found
    return level


def delivery_for_app(app, session):
    """The delivery service of this application, over ``session``: its profiles and webhook hosts come from the application configuration."""
    from pgadmin.cdeadmin.report_delivery import APP_EXTENSION_KEY as DELIVERY_KEY
    from ..bi.webhook import WebhookChannel
    from .access import SessionDirectory
    from .delivery import JobDeliveryService
    from .runner import owner_reader
    jobs = BIJobService(session, project_access_for=project_level_for(app))
    webhook = WebhookChannel(app.config.get('CDEADMIN_BI_WEBHOOK_HOSTS', {}), timeout=app.config.get('CDEADMIN_BI_WEBHOOK_TIMEOUT', 5))
    return JobDeliveryService(
        session, jobs, jobs.access, SessionDirectory(session), lambda user_id: owner_reader(app, user_id, CacheEngine(store_for_app(app))),
        delivery=app.extensions.get(DELIVERY_KEY), webhook=webhook, external=app.config.get('CDEADMIN_BI_EXTERNAL_RECIPIENTS', {}))


def embeds_for_app(app, session):
    """The embed service of this application, over ``session``.  Its settings use the earlier module's names, so one setting governs both; the request
    budgets live in the application, not in the request."""
    from pgadmin.cdeadmin.report_scheduler.crypto import WorkerKeyRing
    from ..bi.embeds import TokenBuckets
    from .access import SessionDirectory  # noqa: F401  (the access object of the job service carries its own directory)
    from .embeds import DEFAULTS, JobEmbedService
    from .runner import owner_reader
    config = {'enabled': bool(app.config.get('CDEADMIN_BI_EMBED_ENABLED', False)), 'allow_downloads': bool(app.config.get('CDEADMIN_BI_EMBED_ALLOW_DOWNLOADS', False))}
    for key, name in (('max_token_lifetime', 'CDEADMIN_BI_EMBED_MAX_TOKEN_LIFETIME'), ('clock_skew', 'CDEADMIN_BI_EMBED_CLOCK_SKEW'),
                      ('max_rows', 'CDEADMIN_BI_EMBED_MAX_ROWS'), ('max_embeds_per_user', 'CDEADMIN_BI_EMBED_MAX_PER_USER'), ('ip_rate', 'CDEADMIN_BI_EMBED_IP_RATE'),
                      ('embed_rate', 'CDEADMIN_BI_EMBED_RATE')):
        if name in app.config:
            config[key] = app.config[name]
    limits = app.extensions.get('cdeadmin_bi_job_embed_limits')
    if limits is None:
        merged = {**DEFAULTS, **config}
        limits = app.extensions['cdeadmin_bi_job_embed_limits'] = (TokenBuckets(*merged['ip_rate']), TokenBuckets(*merged['embed_rate']))
    jobs = BIJobService(session, project_access_for=project_level_for(app))
    ring = WorkerKeyRing(app.config.get('CDEADMIN_REPORT_WORKER_KEYS', {}), app.config.get('CDEADMIN_REPORT_WORKER_ACTIVE_KEY_ID'))
    return JobEmbedService(session, jobs, jobs.access, ring, lambda user_id: owner_reader(app, user_id, CacheEngine(store_for_app(app))), config=config, limiters=limits)


def publications_for_app(app, session):
    """The publication service of this application, over ``session``; the request budgets live in the application."""
    from ..bi.embeds import TokenBuckets
    from .publications import DEFAULTS, JobPublicationService
    from .runner import owner_reader
    config = {'enabled': bool(app.config.get('CDEADMIN_BI_DASHBOARD_SERVER_ENABLED', False))}
    for key, name in (('max_devices', 'CDEADMIN_BI_DASHBOARD_SERVER_MAX_DEVICES'), ('max_device_days', 'CDEADMIN_BI_DASHBOARD_SERVER_MAX_DEVICE_DAYS'),
                      ('ip_rate', 'CDEADMIN_BI_DASHBOARD_SERVER_IP_RATE'), ('device_rate', 'CDEADMIN_BI_DASHBOARD_SERVER_DEVICE_RATE')):
        if name in app.config:
            config[key] = app.config[name]
    limits = app.extensions.get('cdeadmin_bi_job_kiosk_limits')
    if limits is None:
        merged = {**DEFAULTS, **config}
        limits = app.extensions['cdeadmin_bi_job_kiosk_limits'] = (TokenBuckets(*merged['ip_rate']), TokenBuckets(*merged['device_rate']))
    jobs = BIJobService(session, project_access_for=project_level_for(app))
    return JobPublicationService(session, jobs, jobs.access, lambda user_id: owner_reader(app, user_id, CacheEngine(store_for_app(app))), config=config, limiters=limits)


def ai_for_app(app, session):
    """The AI draft service of this application: off unless the administrator sets CDEADMIN_BI_AI_ENABLED; only the hosts of CDEADMIN_BI_AI_HOSTS and the built-in providers are reachable."""
    from ..bi.embeds import TokenBuckets
    from .ai.drafting import DEFAULTS, AiDraftService
    from .ai.registry import HostPolicy
    limiter = app.extensions.get('cdeadmin_bi_ai_limiter')
    if limiter is None:
        limiter = app.extensions['cdeadmin_bi_ai_limiter'] = TokenBuckets(*app.config.get('CDEADMIN_BI_AI_RATE', DEFAULTS['rate']))
    jobs = BIJobService(session, project_access_for=project_level_for(app))
    transport = app.extensions.get('cdeadmin_bi_ai_transport')
    policy = HostPolicy(bool(app.config.get('CDEADMIN_BI_AI_ENABLED', False)), app.config.get('CDEADMIN_BI_AI_HOSTS', {}))
    return AiDraftService(session, jobs, jobs.access, policy, transport, limiter=limiter)


def init_app(app) -> None:
    """Register the blueprint (idempotent).  The local BI database is opened on first use."""
    from flask import Blueprint, current_app, jsonify, request
    from flask_security import current_user
    from pgadmin.user_login_check import pga_login_required

    if 'cdeadmin_bi_jobs' in app.blueprints:
        return
    api = Blueprint('cdeadmin_bi_jobs', __name__)

    def uid() -> int:
        return int(current_user.id)

    def service() -> BIJobService:
        from pgadmin.model import db
        svc = BIJobService(db.session, purge_cache=lambda job_id, ds: _purge(job_id, ds),
                           git_root=os.path.join(os.path.dirname(local_store_path(current_app)), 'git'), project_access=project_access,
                           project_access_for=project_level_for(current_app))
        return svc

    def library() -> BIJobLibrary:
        return BIJobLibrary(service())

    def fetch(job_id):
        """The job as the caller may read it, with its caches scoped to the caller.

        A cache holds rows pulled with someone's credentials.  The owner's are the owner's alone (AN-SHR-09, owner decision
        2026-12-02): anyone else reads and refreshes a private copy of their own, keyed by user, and never a shared one."""
        from .runner import scoped_job
        return scoped_job(service().get(uid(), job_id), uid())

    def project_access(project_key):
        """The signed-in user's access level to a project (viewer, editor, manager, owner), or None."""
        from pgadmin.cdeadmin.workspace.assets import service_for_app as assets_for_app
        _, level = assets_for_app(current_app).repository.accessible_project(
            current_user.id, tuple(role.id for role in current_user.roles), project_key)
        return level

    def _purge(job_id, ds):
        if ds.get('mode') in ('cached', 'local'):
            CacheEngine(store_for_app(current_app)).purge(job_id, ds)

    def respond(callback):
        try:
            return jsonify(success=1, data=callback())
        except JobNotFound as exc:
            return jsonify(success=0, errormsg=str(exc)), 404
        except NotPermitted as exc:
            return jsonify(success=0, errormsg=str(exc)), 403
        except (JobConflict, JobFrozen, st.StatusError) as exc:
            return jsonify(success=0, errormsg=str(exc)), 409
        except BIJobError as exc:
            return jsonify(success=0, errormsg=str(exc), path=exc.path), 400
        except Exception as exc:
            if type(exc).__name__ == 'EndpointRegistrationError' and 'verified' in str(exc):
                return jsonify(success=0, code='connection_not_open',
                               errormsg='The connection is not open. Open it in the Data Navigator, then try again.'), 409
            if type(exc).__name__ == 'ProviderWorkspaceError':
                return jsonify(success=0, errormsg=str(exc)), 400
            current_app.logger.exception('Unexpected BI job failure')
            return jsonify(success=0, errormsg='BI job request failed.'), 500

    def body() -> dict[str, Any]:
        return request.get_json(silent=True) or {}

    def server_for(server_id):
        from pgadmin.model import Server
        server = Server.query.filter_by(id=int(server_id), user_id=uid()).first()
        if server is None:
            raise JobNotFound('connection not found', path=str(server_id))
        return server

    def workspace():
        from pgadmin.cdeadmin.workspace.service import service_for_app as provider_workspace_for_app
        return provider_workspace_for_app(current_app)

    def datasource(job, name):
        for d in job['datasources']:
            if d['name'] == name:
                return d
        raise JobNotFound('datasource not found', path=name)

    def remote(job, ds, action, extra=None):
        conn = next((c for c in job['connections'] if c['connection_ref'] == ds.get('connection_ref')), None)
        if conn is None or conn.get('server_id') is None:
            raise BIJobError('the datasource has no open connection', path=ds['name'])
        req = dict(extra or {}, datasource=ds, job_id=job['job_id'])
        return workspace().bi_action(server_for(conn['server_id']), action, req)

    def route(rule, **kw):
        def deco(fn):
            return api.route(PREFIX + rule, **kw)(pga_login_required(fn))
        return deco

    # ---- jobs -----------------------------------------------------------------------------------------------------
    @route('', methods=['GET', 'POST'])
    def jobs():
        if request.method == 'GET':
            a = request.args
            return respond(lambda: service().list(uid(), type=a.get('type'), status=a.get('status'),
                                                  project_ref=a.get('project'),
                                                  include_deprecated=a.get('deprecated', '1') != '0'))
        b = body()
        return respond(lambda: service().create(uid(), name=b.get('name'), type=b.get('type', 'private_local'),
                                                description=b.get('description', ''), project_ref=b.get('project_ref'),
                                                collection=b.get('collection', ''), tags=b.get('tags') or (),
                                                language=b.get('language', 'en')))

    @route('/<job_id>', methods=['GET', 'PUT', 'DELETE'])
    def job(job_id):
        if request.method == 'GET':
            return respond(lambda: service().get(uid(), job_id))
        if request.method == 'DELETE':
            # The same rule as the Library's permanent delete: the job is in the trash and the person types its exact name (?confirm= or the body).
            return respond(lambda: library().delete_permanently(uid(), job_id, request.args.get('confirm') or body().get('confirm')) or {'deleted': True})
        b = body()
        return respond(lambda: service().update(uid(), job_id, {k: v for k, v in b.items() if k != 'expected_version'},
                                                expected_version=b.get('expected_version')))

    @route('/<job_id>/connections', methods=['PUT'])
    def connections(job_id):
        b = body()
        return respond(lambda: service().set_connections(uid(), job_id, b.get('connections') or [],
                                                         expected_version=b.get('expected_version')))

    @route('/<job_id>/datasources/<name>', methods=['PUT', 'DELETE'])
    def datasource_route(job_id, name):
        b = body()
        if request.method == 'DELETE':
            return respond(lambda: service().remove_datasource(uid(), job_id, name, expected_version=b.get('expected_version')))
        return respond(lambda: service().set_datasource(uid(), job_id, dict(b.get('datasource') or {}, name=name),
                                                        expected_version=b.get('expected_version')))

    @route('/<job_id>/displays', methods=['PUT'])
    def displays(job_id):
        b = body()
        return respond(lambda: service().set_display(uid(), job_id, b.get('display') or {}, expected_version=b.get('expected_version')))

    @route('/<job_id>/dashboards', methods=['PUT'])
    def dashboards(job_id):
        b = body()
        return respond(lambda: service().set_dashboard(uid(), job_id, b.get('dashboard') or {}, expected_version=b.get('expected_version')))

    @route('/<job_id>/dashboards/<name>', methods=['DELETE'])
    def dashboard_remove(job_id, name):
        return respond(lambda: service().remove_dashboard(uid(), job_id, name, expected_version=body().get('expected_version')))

    @route('/<job_id>/displays/<name>', methods=['DELETE'])
    def display_remove(job_id, name):
        return respond(lambda: service().remove_display(uid(), job_id, name, expected_version=body().get('expected_version')))

    @route('/<job_id>/displays/<name>/ddn', methods=['GET'])
    def display_ddn_route(job_id, name):
        """The SBN document of a display, built from its datasource's current rows."""
        def go():
            from .display import MAX_ROWS, aggregate_rows, apply_date_grain, apply_filters, apply_result_policy, category_of, viewer_ddn
            j = fetch(job_id)
            display = next((d for d in j['displays'] if d['name'] == name), None)
            if display is None:
                raise JobNotFound('display not found', path=name)
            try:
                chosen = json.loads(request.args.get('filters') or '{}')
            except ValueError:
                raise BIJobError('filters must be JSON', path='filters')
            ttl = (display.get('result_policy') or {}).get('cache_ttl', DEFAULT_TTL)

            def compute():
                from .runner import display_table
                table = display_table(read_rows, j, display, chosen)
                columns, rows = table['columns'], table['rows']
                data = {'stale': table['stale'], 'state': table['state']}
                ddn_text = viewer_ddn(display, columns, rows)
                # ScratchBird Studio draws the document itself, on the host: the scene is laid out and cut into tiles here (studio_scene_engine), so the
                # browser only paints the tiles it is sent; it never runs the SBN project's example runtime.
                from pgadmin.cdeadmin.design_store.studio_scene_engine import compile_studio_scene, slice_scene_response
                scene = slice_scene_response(compile_studio_scene(ddn_text, view_id=None, tile_size=1024))
                return {'ddn_text': ddn_text, 'scene': scene, 'display': display, 'category': category_of(display, columns, rows),
                        'row_count': len(rows), 'stale': bool(data.get('stale')), 'state': data.get('state')}
            result, reused = RESULTS.run(make_key(j['job_id'], uid(), display, chosen, j.get('version')), ttl, compute, bypass=request.args.get('fresh') == '1')
            return dict(result, reused=reused)
        return respond(go)

    @route('/<job_id>/displays/<name>/detail', methods=['GET'])
    def display_detail(job_id, name):
        """Drill-through: the rows under a display, filtered by every active filter (query ``filters``), not grouped."""
        def go():
            from .display import MAX_DRILL_ROWS, MAX_ROWS, apply_result_policy, detail_rows
            j = fetch(job_id)
            display = next((d for d in j['displays'] if d['name'] == name), None)
            if display is None:
                raise JobNotFound('display not found', path=name)
            try:
                chosen = json.loads(request.args.get('filters') or '{}')
            except ValueError:
                raise BIJobError('filters must be JSON', path='filters')
            data = read_rows(j, datasource(j, display['datasources'][0]), MAX_ROWS)
            data = dict(data, **dict(zip(('columns', 'rows'), apply_result_policy(display.get('result_policy'), data['columns'], data['rows']))))
            out = detail_rows(chosen if isinstance(chosen, dict) else {}, data['columns'], data['rows'],
                              limit=min(request.args.get('limit', (display.get('result_policy') or {}).get('page_size', 200), type=int), MAX_DRILL_ROWS))
            return dict(out, stale=bool(data.get('stale')), state=data.get('state'), warnings=data.get('warnings') or [])
        return respond(go)

    @route('/<job_id>/displays/<name>/export', methods=['GET'])
    def display_export(job_id, name):
        """The rows of a display as a file, under the filters of the viewer.  Off unless the display's result policy allows the format; the
        policy's redacted columns are never in the file (AN-RES-01, AN-RES-02)."""
        def go():
            from .display import MAX_ROWS, apply_filters, apply_result_policy, export_result
            j = fetch(job_id)
            display = next((d for d in j['displays'] if d['name'] == name), None)
            if display is None:
                raise JobNotFound('display not found', path=name)
            policy = display.get('result_policy') or {}
            fmt = request.args.get('format', 'csv')
            if not (policy.get('export') or {}).get('allowed') or fmt not in policy['export']['formats']:
                raise NotPermitted('export is off for this display, or not in this format')
            try:
                chosen = json.loads(request.args.get('filters') or '{}')
            except ValueError:
                raise BIJobError('filters must be JSON', path='filters')
            data = read_rows(j, datasource(j, display['datasources'][0]), display.get('row_limit', MAX_ROWS))
            columns, rows = apply_result_policy(policy, data['columns'], data['rows'])
            rows = apply_filters(chosen if isinstance(chosen, dict) else {}, columns, rows)
            keep = [i for i, c in enumerate(columns) if not str(c).startswith('_')]
            return export_result([columns[i] for i in keep], [[r[i] for i in keep] for r in rows], fmt, display['name'])
        return respond(go)

    @route('/import/monitoring', methods=['POST'])
    def import_monitoring():
        """A monitoring dashboard (its SBN, ``ddn_text``) as a new job of static metric cards.  Nothing live, no binding, no credential."""
        b = body()
        return respond(lambda: service().import_monitoring(uid(), str(b.get('ddn_text') or ''), str(b.get('title') or '')))

    @route('/<job_id>/usage', methods=['GET'])
    def job_usage(job_id):
        """Where a datasource, display or dashboard of the job is used (query ``kind`` and ``name``)."""
        from .usage import where_used
        return respond(lambda: where_used(service().get(uid(), job_id), request.args.get('kind', ''), request.args.get('name', '')))

    @route('/<job_id>/compare', methods=['GET'])
    def job_compare(job_id):
        """What changed from another revision of the job (query ``with``, default the revision it was made from) to this one."""
        def go():
            from .usage import compare_jobs
            new = service().get(uid(), job_id)
            other = request.args.get('with') or (new.get('revision_of') or {}).get('job_id')
            if not other:
                raise BIJobError('this job has no earlier revision; name the job to compare with', path='with')
            old = service().get(uid(), other)                 # the caller must be allowed to read both
            return dict(compare_jobs(old, new), old={'job_id': other, 'revision': old['revision']}, new={'job_id': job_id, 'revision': new['revision']})
        return respond(go)

    @route('/<job_id>/dashboards/<name>/filter-values', methods=['GET'])
    def dashboard_filter_values(job_id, name):
        """The distinct values of each of a dashboard's filter columns, read from the datasources its displays use."""
        def go():
            from .display import MAX_ROWS, distinct_values
            j = fetch(job_id)
            board = next((b for b in j.get('dashboards', []) if b['name'] == name), None)
            if board is None:
                raise JobNotFound('dashboard not found', path=name)
            used = []
            for n in board['displays']:
                shown = next((d for d in j['displays'] if d['name'] == n), None)
                if shown and shown['datasources'][0] not in used:
                    used.append(shown['datasources'][0])
            values = {f['column']: [] for f in board['filters']}
            for source in used:
                ds = datasource(j, source)
                data = read_rows(j, ds, MAX_ROWS)
                for column, found in distinct_values(list(values), data['columns'], data['rows']).items():
                    values[column] = sorted(set(values[column]) | set(found))[:200]
            return {'values': values}
        return respond(go)

    @route('/git/settings', methods=['GET'])
    def git_settings():
        """The application-wide Git default as stored, and the settings in force for a job without a project."""
        return respond(lambda: {'application': service().git_settings('application'), 'effective': service().effective_git(None),
                                'administrator': bool(current_user.has_role('Administrator'))})

    @route('/git/settings', methods=['PUT'])
    def git_settings_put():
        """Replace the application-wide Git default (administrators only).  Project scopes are not editable over HTTP yet."""
        def go():
            if not current_user.has_role('Administrator'):
                raise NotPermitted('only an administrator may change the application Git settings')
            return {'application': service().set_git_settings('application', '', body().get('settings') or {})}
        return respond(go)

    @route('/git/projects/<project_ref>', methods=['GET'])
    def git_project(project_ref):
        """A project's Git settings at each scope, those in force, and what the signed-in user may change."""
        return respond(lambda: service().project_git(project_ref, administrator=bool(current_user.has_role('Administrator'))))

    @route('/git/projects/<project_ref>', methods=['PUT'])
    def git_project_put(project_ref):
        """Replace the project setting (project managers) or the project override (administrators); a key left out is inherited."""
        b = body()
        return respond(lambda: service().set_project_git(project_ref, b.get('scope'), b.get('settings') or {},
                                                         administrator=bool(current_user.has_role('Administrator'))))

    @route('/git/credentials', methods=['GET'])
    def git_credentials():
        """The signed-in user's saved Git credentials: host, user name and kind.  A secret is never returned."""
        return respond(lambda: service().git_credentials(uid()))

    @route('/git/credentials', methods=['PUT'])
    def git_credential_save():
        """Save the signed-in user's credential for one Git host, encrypted under the vault key."""
        b = body()
        return respond(lambda: service().save_git_credential(uid(), b.get('host'), b.get('username'), b.get('secret'), b.get('kind') or 'token'))

    @route('/git/credentials/<host>', methods=['DELETE'])
    def git_credential_delete(host):
        def go():
            service().delete_git_credential(uid(), host)
            return {'deleted': host}
        return respond(go)

    @route('/git/clone', methods=['POST'])
    def git_clone():
        """Clone a remote repository into a new or empty folder, on the user's request, using the user's saved credential for its host."""
        b = body()
        return respond(lambda: service().clone_repository(uid(), b.get('url'), b.get('folder'), b.get('branch') or 'main'))

    @route('/<job_id>/git/pull', methods=['POST'])
    def git_pull(job_id):
        return respond(lambda: service().git_pull(uid(), job_id))

    @route('/<job_id>/git/push', methods=['POST'])
    def git_push(job_id):
        return respond(lambda: service().git_push(uid(), job_id))

    @route('/<job_id>/git/commit', methods=['POST'])
    def git_commit(job_id):
        """Commit the job's SBN file to its repository (local only; nothing is pushed)."""
        return respond(lambda: service().commit_to_git(uid(), job_id, trigger='manual', message=str(body().get('message') or '')[:200]))

    @route('/<job_id>/git/restore', methods=['POST'])
    def git_restore(job_id):
        """Bring the job back as it was at a commit of its history, as a new job."""
        return respond(lambda: service().restore_from_git(uid(), job_id, str(body().get('commit') or '')))

    @route('/<job_id>/git/history', methods=['GET'])
    def git_history(job_id):
        return respond(lambda: service().git_history(uid(), job_id, request.args.get('limit', 50, type=int)))

    @route('/<job_id>/import/<source>', methods=['POST'])
    def import_bundle(job_id, source):
        """Import a Superset or Metabase export (multipart field ``bundle``, form fields ``connection_ref`` and ``apply``)."""
        def go():
            service().require_level(uid(), job_id, 'edit', 'change')   # before any input is read
            from .import_common import MAX_TOTAL_BYTES
            upload = request.files.get('bundle')
            if upload is None:
                raise BIJobError('attach the export file', path='bundle')
            data = upload.stream.read(MAX_TOTAL_BYTES + 1)
            if len(data) > MAX_TOTAL_BYTES:
                raise BIJobError('the file is too large to import', path='bundle')
            return service().import_bundle(uid(), job_id, source, data, request.form.get('connection_ref') or '',
                                           apply=request.form.get('apply', '1') != '0')
        return respond(go)

    @route('/<job_id>/convert/legacy', methods=['POST'])
    def convert_legacy(job_id):
        """Convert a project's earlier BI questions and dashboards into this job (JSON ``project_id``, ``connection_ref``, ``apply``)."""
        b = body()

        def go():
            service().require_level(uid(), job_id, 'edit', 'change')   # before any input is read: no access looks like a missing job
            return service().convert_legacy(uid(), job_id, legacy_designs(str(b.get('project_id') or '')), str(b.get('connection_ref') or ''),
                                            apply=bool(b.get('apply', True)), expected_version=b.get('expected_version'))
        return respond(go)

    @route('/<job_id>/export/<target>', methods=['POST'])
    def export_bundle(job_id, target):
        """The job as a Superset export bundle: JSON with the base64 ZIP, its file name, counts and the loss report."""
        return respond(lambda: service().export_bundle(uid(), job_id, target))

    @route('/<job_id>/run-as', methods=['PUT'])
    def run_as(job_id):
        b = body()
        return respond(lambda: service().set_run_as(uid(), job_id, b.get('mode'), b.get('account_ref'),
                                                    expected_version=b.get('expected_version')))

    # ---- status, revision, location, deprecation --------------------------------------------------------------------
    @route('/<job_id>/checks', methods=['GET'])
    def checks(job_id):
        return respond(lambda: service().checks(uid(), job_id))

    @route('/<job_id>/status', methods=['POST'])
    def status(job_id):
        b = body()
        return respond(lambda: service().move_status(uid(), job_id, b.get('target'), comment=b.get('comment', '')))

    @route('/<job_id>/revision', methods=['POST'])
    def revision(job_id):
        return respond(lambda: service().new_revision(uid(), job_id))

    @route('/<job_id>/type', methods=['PUT'])
    def type_route(job_id):
        return respond(lambda: service().move_type(uid(), job_id, body().get('type')))

    @route('/by-project/<project_ref>', methods=['GET'])
    def jobs_of_project(project_ref):
        """What a project reads of the signed-in user's jobs attached to it: identity and status, never content."""
        return respond(lambda: service().jobs_of_project(uid(), project_ref))

    @route('/<job_id>/project', methods=['PUT'])
    def project(job_id):
        return respond(lambda: service().attach_project(uid(), job_id, body().get('project_ref')))

    @route('/<job_id>/deprecation', methods=['POST'])
    def deprecation(job_id):
        b = body()
        return respond(lambda: service().confirm_deprecation(uid(), job_id, target_kind=b.get('target_kind'),
                                                             replacement_job_id=b.get('replacement_job_id'),
                                                             reason=b.get('reason', '')))

    # ---- the connection: catalog and preview over the user's own connection ---------------------------------------
    @route('/catalog', methods=['POST'])
    def catalog_route():
        b = body()
        return respond(lambda: workspace().bi_action(server_for(b.get('server_id')), 'bi_job_catalog', {}))

    @route('/columns', methods=['POST'])
    def columns_route():
        b = body()
        return respond(lambda: workspace().bi_action(server_for(b.get('server_id')), 'bi_job_columns',
                                                     {'name': b.get('name'), 'schema': b.get('schema')}))

    @route('/preview', methods=['POST'])
    def preview_route():
        b = body()
        return respond(lambda: workspace().bi_action(server_for(b.get('server_id')), 'bi_job_preview',
                                                     {'datasource': b.get('datasource'), 'limit': b.get('limit'),
                                                      'values': b.get('values')}))

    @route('/query/remote', methods=['POST'])
    def query_builder_remote():
        """The builder's requests for a query that runs on a connection: the workspace ``sql_builder`` action of that
        connection (its options, catalog and dialect), the same one the SQL Editor uses."""
        b = body()
        return respond(lambda: workspace().sql_builder(server_for(b.get('server_id')), b.get('request') or {}))

    # ---- the query builder over the job's own datasources (SQ-15, SQ-17) ----------------------------------------------
    @route('/<job_id>/query/builder', methods=['POST'])
    def query_builder(job_id):
        """The builder's requests for a query that runs locally: its options and tables are the job's cached datasources,
        and it is written in the local database's FirebirdSQL.  Same operations as the workspace ``sql_builder`` action."""
        from . import local_query as lq
        b = body()

        def go():
            request_body = b.get('request') or {}
            op = request_body.get('operation')
            j = fetch(job_id)
            if op == 'options':
                return lq.options_for_job(j['datasources'])
            if op == 'parse':
                from pgadmin.cdeadmin.sdk.sql_parser import parse
                return parse(request_body.get('sql'))
            if op == 'ddn':
                from pgadmin.cdeadmin.workspace.query_builder_ddn import build_query_builder_ddn
                return build_query_builder_ddn(request_body.get('model'), join_cardinalities=request_body.get('join_cardinalities'))
            model = request_body.get('model')
            if op == 'source':
                return {'source': lq.readable_source(model, lq.relations_of(model)), 'language_profile': 'firebird-sql'}
            if op == 'preview_stage':
                stage = request_body.get('stage')
                sliced = lq.stage_model(model, stage)
                sources = {d['name']: d for d in j['datasources']}
                ds = {'name': 'preview', 'mode': 'live', 'run': 'local', 'inputs': lq.relations_of(sliced),
                      'object': {'kind': 'query', 'name': 'preview', 'model': sliced}}
                result = engine().read_query(j['job_id'], ds, sources, limit=min(int(request_body.get('limit') or 50), 100))
                return {'stage': stage, 'source': lq.readable_source(sliced, ds['inputs']), 'language_profile': 'firebird-sql',
                        'columns': [{'name': n} for n in result['columns']], 'rows': result['rows'],
                        'row_count': len(result['rows']), 'truncated': any(w['kind'] == 'row_cap' for w in result.get('warnings', [])),
                        'warnings': result.get('warnings', [])}
            raise BIJobError('the builder request is invalid')
        return respond(go)

    # ---- caches -----------------------------------------------------------------------------------------------------
    def read_rows(j, ds, limit):
        """Rows of a datasource of the job: queried live, joined locally, or read from its cache."""
        if ds.get('run') == 'local':                     # a query over the cached copies of other datasources (SQ-17)
            sources = {d['name']: d for d in j['datasources']}
            return engine().read_query(j['job_id'], ds, sources, limit=min(limit, 5000))
        if ds['mode'] == 'live':
            return remote(j, ds, 'bi_job_preview', {'limit': min(limit, 200)})
        if ds['mode'] == 'joined':
            sources = {d['name']: d for d in j['datasources']}
            return engine().read_joined(j['job_id'], ds, sources, limit=limit)
        return engine().read(j['job_id'], ds, limit=limit)

    def legacy_designs(project_id):
        from pgadmin.cdeadmin.design_store.service import store_for_app as design_store_for_app
        from .legacy_read import read_legacy_designs
        return read_legacy_designs(design_store_for_app(current_app), project_id)

    def engine():
        return CacheEngine(store_for_app(current_app))

    @route('/<job_id>/joins/sql', methods=['POST'])
    def join_sql(job_id):
        """The FirebirdSQL and output columns of a join definition, checked against the job's datasources; nothing is saved."""
        b = body()
        return respond(lambda: service().preview_join(uid(), job_id, b.get('datasource') or {}))

    @route('/<job_id>/datasources/<name>/cache', methods=['GET'])
    def cache_status(job_id, name):
        def go():
            j = fetch(job_id)
            ds = datasource(j, name)
            if ds['mode'] == 'live':
                return {'mode': 'live'}
            e = engine()
            if ds['mode'] == 'joined':
                by = {d['name']: d for d in j['datasources']}
                inputs = [dict(e.status(job_id, by[n]), name=n) for n in ds['derived']['inputs'] if by.get(n, {}).get('mode') in ('cached', 'local')]
                return {'mode': 'joined', 'inputs': [{k: i.get(k) for k in ('name', 'state', 'stale', 'last_success_at', 'num_rows')} for i in inputs]}
            row = e.status(job_id, ds)
            row['log'] = e.log(row['cache_id'], 20)
            row['snapshots'] = e.snapshots(row['cache_id'])
            row.pop('schema_json', None)
            row.pop('settings_json', None)
            return row
        return respond(go)

    @route('/<job_id>/datasources/<name>/cache/refresh', methods=['POST'])
    def cache_refresh(job_id, name):
        def go():
            j = fetch(job_id)
            ds = datasource(j, name)
            if ds['mode'] != 'cached':
                raise BIJobError('only a cached datasource is refreshed', path=name)
            RESULTS.drop_job(j['job_id'])
            return remote(j, ds, 'bi_job_refresh', {'trigger': 'manual', 'values': body().get('values')})
        return respond(go)

    @route('/<job_id>/datasources/<name>/rows', methods=['GET'])
    def rows(job_id, name):
        def go():
            j = fetch(job_id)
            ds = datasource(j, name)
            return read_rows(j, ds, request.args.get('limit', 50 if ds['mode'] == 'live' else 200, type=int))
        return respond(go)

    @route('/<job_id>/datasources/<name>/write', methods=['POST'])
    def write(job_id, name):
        def go():
            j = fetch(job_id)
            service().require_level(uid(), job_id, 'edit', 'edit the data of')
            if j['frozen']:
                raise JobFrozen('an approved job is frozen', path=job_id)
            b = body()
            RESULTS.drop_job(j['job_id'])
            return engine().write(j['job_id'], datasource(j, name), b.get('kind'), b.get('values') or {}, user=str(current_user.email or ''))
        return respond(go)


    # ---- library: collections, placement, tags, pins, recents, trash (AN-LIB) -------------------------------------------
    @route('/library/items', methods=['GET'])
    def library_items():
        a = request.args
        return respond(lambda: library().items(uid(), text=a.get('text', ''), tag=a.get('tag') or None,
                                               bookmarked=a.get('bookmarked') == '1', collection_id=a.get('collection') if 'collection' in a else None,
                                               include_archived=a.get('archived', '1') != '0', sort=a.get('sort', 'edited')))

    @route('/library/overview', methods=['GET'])
    def library_overview():
        def go():
            lib = library()
            return {'collections': lib.collections(uid()), 'tags': lib.tag_counts(uid()), 'recents': lib.recents(uid()),
                    'trash': {'used': lib.trash_used(uid()), 'limit': lib.trash_limit(uid()), 'count': len(lib.trashed(uid()))}}
        return respond(go)

    # ---- Monitor and Settings (docs/ANALYTICS_MODULE.md AN-MON-01, AN-ADM-01, AN-ADM-02, AN-LIB-20) -----------------------------------------
    @route('/monitor', methods=['GET'])
    def monitor_overview():
        """Usage and health of Analytics for the signed-in user. Read only: Retry, Pause and Resume use the routes that already check permissions."""
        def go():
            from . import settings as bi_settings
            from .monitor import AnalyticsMonitor

            def jobs(user_id):
                out = []
                for item in library().items(user_id):
                    try:
                        out.append(fetch(item['job_id']))
                    except Exception:  # noqa: BLE001 - one unreadable job hides no other
                        continue
                return out

            def fleet(user_id, job_id):
                found = []
                for item in publications().list(user_id, job_id):
                    try:
                        found.append(publications().get(user_id, item['id']))
                    except Exception:  # noqa: BLE001
                        continue
                return [dict(p, fleet=p.get('fleet') or []) for p in found]
            lib = library()
            monitor = AnalyticsMonitor(
                jobs=jobs, peek=engine().peek, log=engine().log, deliveries=lambda user_id, job_id: delivery().list(user_id, job_id),
                history=lambda user_id, delivery_id, limit: delivery().history(user_id, delivery_id, limit), publications=fleet,
                trash=lambda user_id: (lib.trash_used(user_id), lib.trash_limit(user_id)),
                result_limit=bi_settings.result_allowance(current_app.config))
            try:
                return monitor.overview(uid(), request.args.get('window', '24h'))
            except ValueError as error:
                raise BIJobError(str(error), path='window') from None
        return respond(go)

    @route('/settings', methods=['GET'])
    def analytics_settings():
        def go():
            from . import settings as bi_settings
            lib = library()
            return {'keys': bi_settings.describe(current_app.config),
                    'allowance': {'trash': {'used': lib.trash_used(uid()), 'limit': lib.trash_limit(uid())},
                                  'results': {'limit': bi_settings.result_allowance(current_app.config), 'enforced': False}}}
        return respond(go)

    @route('/collections', methods=['POST'])
    def collection_create():
        b = body()
        return respond(lambda: library().create_collection(uid(), name=b.get('name'), parent_id=b.get('parent_id'),
                                                           description=b.get('description', '')))

    @route('/collections/<collection_id>', methods=['PUT', 'DELETE'])
    def collection_item(collection_id):
        if request.method == 'DELETE':
            return respond(lambda: library().delete_collection(uid(), collection_id) or {'deleted': True})
        b = body()

        def go():
            lib, out = library(), None
            if 'name' in b:
                out = lib.rename_collection(uid(), collection_id, b['name'])
            if 'parent_id' in b:
                out = lib.move_collection(uid(), collection_id, b['parent_id'])
            if out is None:
                raise BIJobError('send a name or a parent_id')
            return out
        return respond(go)

    @route('/<job_id>/placement', methods=['PUT'])
    def job_placement(job_id):
        return respond(lambda: library().move_job(uid(), job_id, body().get('collection_id')))

    @route('/<job_id>/rename', methods=['POST'])
    def job_rename(job_id):
        return respond(lambda: library().rename_job(uid(), job_id, body().get('name')))

    @route('/<job_id>/duplicate', methods=['POST'])
    def job_duplicate(job_id):
        return respond(lambda: library().duplicate_job(uid(), job_id, body().get('name')))

    @route('/<job_id>/tags', methods=['POST'])
    def job_tag_add(job_id):
        return respond(lambda: library().add_tag(uid(), job_id, body().get('tag')))

    @route('/<job_id>/tags/<tag>', methods=['DELETE'])
    def job_tag_remove(job_id, tag):
        return respond(lambda: library().remove_tag(uid(), job_id, tag))

    @route('/tags/rename', methods=['POST'])
    def tag_rename():
        b = body()
        return respond(lambda: {'changed': library().rename_tag(uid(), b.get('old'), b.get('new'))})

    @route('/tags/delete', methods=['POST'])
    def tag_delete():
        return respond(lambda: {'changed': library().delete_tag(uid(), body().get('tag'))})

    @route('/<job_id>/flags', methods=['PUT'])
    def job_flags(job_id):
        b = body()
        return respond(lambda: library().set_flag(uid(), job_id, b.get('flag'), b.get('on')))

    @route('/<job_id>/opened', methods=['POST'])
    def job_opened(job_id):
        return respond(lambda: library().opened(uid(), job_id) or {'ok': True})

    @route('/trash', methods=['GET'])
    def trash_list():
        return respond(lambda: library().trashed(uid()))

    @route('/trash/limit', methods=['PUT'])
    def trash_limit():
        return respond(lambda: {'limit': library().set_trash_limit(uid(), body().get('trash_bytes'))})

    @route('/trash/empty', methods=['POST'])
    def trash_empty():
        return respond(lambda: {'deleted': library().empty_trash(uid(), body().get('confirm'))})

    @route('/<job_id>/trash', methods=['POST'])
    def job_trash(job_id):
        return respond(lambda: library().trash(uid(), job_id))

    @route('/<job_id>/restore', methods=['POST'])
    def job_restore(job_id):
        return respond(lambda: library().restore(uid(), job_id))

    @route('/<job_id>/delete-permanently', methods=['POST'])
    def job_delete_permanently(job_id):
        return respond(lambda: library().delete_permanently(uid(), job_id, body().get('confirm')) or {'deleted': True})

    # ---- sharing: levels, grants, inheritance, owner, principals, audit (AN-SHR) ---------------------------------------
    def sharing(go):
        """Sharing answers through BIAccess; its errors are BIErrors: unavailable is 404, a missing level 403, a bad request 400."""
        from pgadmin.cdeadmin.bi.access import BIPermissionDenied
        from pgadmin.cdeadmin.bi.models import BIError

        def run():
            try:
                return go(service().access.access)
            except BIPermissionDenied as exc:
                raise NotPermitted(str(exc)) from None
            except BIError as exc:
                if 'unavailable' in str(exc):
                    raise JobNotFound(str(exc)) from None
                raise BIJobError(str(exc)) from None
        return respond(run)

    @route('/principals', methods=['GET'])
    def principals():
        a = request.args
        return sharing(lambda acc: {'items': acc.search_principals(uid(), a.get('text', ''), a.getlist('kind') or None, a.get('limit', 20, type=int))})

    for kind, base in (('job', '/<rid>'), ('collection', '/collections/<rid>')):
        def make(kind, base):
            suffix = kind

            @route(base + '/access', methods=['GET'], endpoint=f'access_{suffix}')
            def access_get(rid):
                return sharing(lambda acc: acc.effective_access(uid(), kind, 'bi-jobs', rid))

            @route(base + '/grants', methods=['GET', 'POST'], endpoint=f'grants_{suffix}')
            def grants(rid):
                if request.method == 'GET':
                    return sharing(lambda acc: acc.list_grants(uid(), kind, 'bi-jobs', rid))
                b = body()
                return sharing(lambda acc: acc.add_grant(uid(), kind, 'bi-jobs', rid, b.get('principal_type'), b.get('principal_id'), b.get('level')))

            @route(base + '/grants/<grant_id>', methods=['PUT', 'DELETE'], endpoint=f'grant_{suffix}')
            def grant(rid, grant_id):
                if request.method == 'DELETE':
                    return sharing(lambda acc: acc.remove_grant(uid(), kind, 'bi-jobs', rid, grant_id))
                return sharing(lambda acc: acc.update_grant(uid(), kind, 'bi-jobs', rid, grant_id, body().get('level')))

            @route(base + '/inherit', methods=['PUT'], endpoint=f'inherit_{suffix}')
            def inherit(rid):
                return sharing(lambda acc: acc.set_inherit(uid(), kind, 'bi-jobs', rid, body().get('inherit')))

            @route(base + '/owner', methods=['POST'], endpoint=f'owner_{suffix}')
            def owner(rid):
                b = body()
                return sharing(lambda acc: acc.transfer_owner(uid(), kind, 'bi-jobs', rid, b.get('owner_id'), b.get('confirm')))

            @route(base + '/audit', methods=['GET'], endpoint=f'audit_{suffix}')
            def audit(rid):
                return sharing(lambda acc: {'items': acc.audit_trail(uid(), kind, 'bi-jobs', rid)})
        make(kind, base)

    # -- delivery: alerts and subscriptions (docs/ANALYTICS_MODULE.md AN-DLV, phase 6) ----------------------------------------------------------
    def delivery():
        from pgadmin.model import db
        return delivery_for_app(current_app, db.session)

    @route('/deliveries/catalog', methods=['GET'])
    def delivery_catalog():
        return respond(lambda: delivery().catalog(uid()))

    @route('/deliveries/schedule-preview', methods=['POST'])
    def delivery_schedule_preview():
        return respond(lambda: {'next': delivery().preview_schedule(body().get('schedule'), int(body().get('count') or 5))})

    @route('/deliveries/notifications', methods=['GET'])
    def delivery_notifications():
        return respond(lambda: delivery().notifications(uid(), unread_only=request.args.get('unread') == '1', limit=request.args.get('limit', 50, type=int)))

    @route('/deliveries/notifications/read', methods=['POST'])
    def delivery_notifications_read():
        return respond(lambda: delivery().mark_read(uid(), body().get('ids')))

    @route('/<job_id>/deliveries', methods=['GET', 'POST'])
    def job_deliveries(job_id):
        if request.method == 'GET':
            return respond(lambda: {'items': delivery().list(uid(), job_id)})
        return respond(lambda: delivery().create(uid(), job_id, body().get('delivery') or {}))

    @route('/deliveries/<delivery_id>', methods=['GET', 'PUT', 'DELETE'])
    def delivery_one(delivery_id):
        if request.method == 'GET':
            return respond(lambda: delivery().get(uid(), delivery_id))
        if request.method == 'DELETE':
            return respond(lambda: delivery().delete(uid(), delivery_id))
        b = body()
        return respond(lambda: delivery().update(uid(), delivery_id, b.get('expected_revision'), b.get('delivery') or {}))

    @route('/deliveries/<delivery_id>/switch', methods=['POST'])
    def delivery_switch(delivery_id):
        """Turn the outward effect on or off.  A person with manage access only; a caller that declares itself an agent is refused."""
        b = body()
        return respond(lambda: delivery().set_switch(uid(), delivery_id, bool(b.get('on')), actor_kind=str(b.get('actor_kind') or 'human')))

    @route('/deliveries/<delivery_id>/test', methods=['POST'])
    def delivery_test(delivery_id):
        return respond(lambda: delivery().test(uid(), delivery_id))

    @route('/deliveries/<delivery_id>/run', methods=['POST'])
    def delivery_run(delivery_id):
        return respond(lambda: delivery().run_now(uid(), delivery_id))

    @route('/deliveries/<delivery_id>/mute', methods=['POST'])
    def delivery_mute(delivery_id):
        return respond(lambda: delivery().mute(uid(), delivery_id, body().get('minutes')))

    @route('/deliveries/<delivery_id>/unmute', methods=['POST'])
    def delivery_unmute(delivery_id):
        return respond(lambda: delivery().unmute(uid(), delivery_id))

    @route('/deliveries/<delivery_id>/rearm', methods=['POST'])
    def delivery_rearm(delivery_id):
        return respond(lambda: delivery().rearm(uid(), delivery_id))

    @route('/deliveries/<delivery_id>/pause', methods=['POST'])
    def delivery_pause(delivery_id):
        return respond(lambda: delivery().pause(uid(), delivery_id))

    @route('/deliveries/<delivery_id>/resume', methods=['POST'])
    def delivery_resume(delivery_id):
        return respond(lambda: delivery().resume(uid(), delivery_id))

    @route('/deliveries/<delivery_id>/history', methods=['GET'])
    def delivery_history(delivery_id):
        return respond(lambda: {'items': delivery().history(uid(), delivery_id, request.args.get('limit', 50, type=int))})

    # -- embeds: signed, off by default (docs/ANALYTICS_MODULE.md AN-DLV-08 to AN-DLV-10, AN-DLV-13) --------------------------------------------------
    def embeds():
        from pgadmin.model import db
        return embeds_for_app(current_app, db.session)

    @route('/embeds/catalog', methods=['GET'])
    def embed_catalog():
        return respond(lambda: embeds().catalog())

    @route('/<job_id>/embeds', methods=['GET', 'POST'])
    def job_embeds(job_id):
        if request.method == 'GET':
            return respond(lambda: {'items': embeds().list(uid(), job_id)})
        return respond(lambda: embeds().create(uid(), job_id, body().get('embed') or {}))

    @route('/embeds/<embed_id>', methods=['GET', 'PUT', 'DELETE'])
    def embed_one(embed_id):
        if request.method == 'GET':
            return respond(lambda: embeds().get(uid(), embed_id))
        if request.method == 'DELETE':
            return respond(lambda: embeds().delete(uid(), embed_id))
        b = body()
        return respond(lambda: embeds().update(uid(), embed_id, b.get('expected_revision'), b.get('embed') or {}))

    @route('/embeds/<embed_id>/enable', methods=['POST'])
    def embed_enable(embed_id):
        """Turn the embed on.  A person with manage access only; a caller that declares itself an agent is refused."""
        return respond(lambda: embeds().enable(uid(), embed_id, actor_kind=str(body().get('actor_kind') or 'human')))

    @route('/embeds/<embed_id>/disable', methods=['POST'])
    def embed_disable(embed_id):
        return respond(lambda: embeds().disable(uid(), embed_id))

    @route('/embeds/<embed_id>/revoke', methods=['POST'])
    def embed_revoke(embed_id):
        return respond(lambda: embeds().revoke(uid(), embed_id))

    @route('/embeds/<embed_id>/rotate', methods=['POST'])
    def embed_rotate(embed_id):
        return respond(lambda: embeds().rotate(uid(), embed_id))

    @route('/embeds/<embed_id>/retire-key', methods=['POST'])
    def embed_retire_key(embed_id):
        return respond(lambda: embeds().retire_previous_key(uid(), embed_id))

    @route('/embeds/<embed_id>/mint', methods=['POST'])
    def embed_mint(embed_id):
        b = body()
        return respond(lambda: embeds().mint(uid(), embed_id, b.get('params'), b.get('claims'), b.get('ttl_seconds')))

    @route('/embeds/<embed_id>/preview', methods=['POST'])
    def embed_preview(embed_id):
        b = body()
        return respond(lambda: embeds().preview(uid(), embed_id, b.get('params'), b.get('claims')))

    @route('/embeds/<embed_id>/stats', methods=['GET'])
    def embed_stats(embed_id):
        return respond(lambda: {'items': embeds().stats(uid(), embed_id, request.args.get('days', 7, type=int))})

    # -- AI drafting: providers and a draft of one display; it never saves anything (docs/ANALYTICS_MODULE.md AN-AI-01) ----------------------------------
    def ai():
        from pgadmin.model import db
        return ai_for_app(current_app, db.session)

    @route('/ai/providers', methods=['GET', 'POST'])
    def ai_providers():
        if request.method == 'GET':
            return respond(lambda: ai().providers(uid()))
        return respond(lambda: ai().save_provider(uid(), body().get('provider') or {}))

    @route('/ai/providers/<provider_id>', methods=['DELETE'])
    def ai_provider_remove(provider_id):
        return respond(lambda: ai().remove_provider(uid(), provider_id))

    @route('/<job_id>/ai/draft', methods=['POST'])
    def ai_draft(job_id):
        """Draft one display.  The provider key comes in the X-AI-Key header, is used for this request only, and is never stored, logged or returned."""
        b = body()
        key = request.headers.get('X-AI-Key', '')
        return respond(lambda: ai().draft(uid(), job_id, b.get('prompt'), b.get('provider'), b.get('model'), key))

    from . import embed_public
    embed_public.register(app, embeds)
    # -- publication to the dashboard server and its devices (docs/ANALYTICS_MODULE.md AN-DASH-10, AN-DLV-12, AN-DLV-13) ----------------------------------
    def publications():
        from pgadmin.model import db
        return publications_for_app(current_app, db.session)

    @route('/publications/catalog', methods=['GET'])
    def publication_catalog():
        return respond(lambda: publications().catalog())

    @route('/<job_id>/publications', methods=['GET', 'POST'])
    def job_publications(job_id):
        if request.method == 'GET':
            return respond(lambda: {'items': publications().list(uid(), job_id)})
        return respond(lambda: publications().create(uid(), job_id, body().get('publication') or {}))

    @route('/publications/<publication_id>', methods=['GET', 'PUT', 'DELETE'])
    def publication_one(publication_id):
        if request.method == 'GET':
            return respond(lambda: publications().get(uid(), publication_id))
        if request.method == 'DELETE':
            return respond(lambda: publications().delete(uid(), publication_id))
        b = body()
        return respond(lambda: publications().update(uid(), publication_id, b.get('expected_revision'), b.get('publication') or {}))

    @route('/publications/<publication_id>/enable', methods=['POST'])
    def publication_enable(publication_id):
        """Turn the publication on.  A person with manage access only; a caller that declares itself an agent is refused."""
        return respond(lambda: publications().enable(uid(), publication_id, actor_kind=str(body().get('actor_kind') or 'human')))

    @route('/publications/<publication_id>/disable', methods=['POST'])
    def publication_disable(publication_id):
        return respond(lambda: publications().disable(uid(), publication_id))

    @route('/publications/<publication_id>/devices', methods=['POST'])
    def publication_device_mint(publication_id):
        b = body()
        return respond(lambda: publications().mint_device(uid(), publication_id, b.get('label'), b.get('days'), b.get('filters')))

    @route('/publications/<publication_id>/devices/<device_id>', methods=['DELETE'])
    def publication_device_revoke(publication_id, device_id):
        return respond(lambda: publications().revoke_device(uid(), publication_id, device_id))

    from . import kiosk_public
    kiosk_public.register(app, publications)
    app.register_blueprint(api)
    if (app.config.get('CDEADMIN_BI_REFRESH_SCHEDULER', not app.config.get('TESTING'))
            and not os.environ.get('CDEADMIN_BI_NO_SCHEDULER')):
        start_scheduler(app)


def start_scheduler(app):
    """Refresh due cached datasources while the application runs (docs/ANALYTICS_JOB_MODEL.md 5.1; alpha: not headless)."""
    from .scheduler import RefreshScheduler
    if app.extensions.get('cdeadmin_bi_scheduler'):
        return app.extensions['cdeadmin_bi_scheduler']

    def jobs():
        from pgadmin.model import BIJob, db
        with app.app_context():
            svc = BIJobService(db.session)
            for row in db.session.query(BIJob).filter(BIJob.model_json.like('%"cached"%')).all():
                yield row.user_id, svc._public(row)

    def status(job_id, ds):
        return CacheEngine(store_for_app(app)).status(job_id, ds)

    def refresh(user_id, job, ds, trigger='schedule'):
        from pgadmin.model import Server
        from pgadmin.cdeadmin.workspace.service import service_for_app
        conn = next((c for c in job['connections'] if c['connection_ref'] == ds.get('connection_ref')), None)
        if conn is None or conn.get('server_id') is None:
            return
        with app.test_request_context():
            server = Server.query.filter_by(id=int(conn['server_id']), user_id=user_id).first()
            if server is not None:
                service_for_app(app).bi_action(server, 'bi_job_refresh', {'datasource': ds, 'job_id': job['job_id'], 'trigger': trigger})

    def on_error(key, error):
        if type(error).__name__ == 'EndpointRegistrationError':     # the connection is not open: skip quietly, try next time
            return
        app.logger.warning('BI job refresh of %s failed: %s', key, error)

    from .event_watcher import EventWatcher

    def native_events(user_id, job, ds, payload):
        """Run a native Firebird event action for the datasource's connection, as its owner."""
        from pgadmin.model import Server
        from pgadmin.cdeadmin.workspace.service import service_for_app
        conn = next((c for c in job['connections'] if c['connection_ref'] == ds.get('connection_ref')), None)
        if conn is None or conn.get('server_id') is None or not conn.get('database_target_id'):
            raise ValueError('an event trigger needs a connection with a registered database')
        with app.test_request_context():
            server = Server.query.filter_by(id=int(conn['server_id']), user_id=user_id).first()
            if server is None:
                raise ValueError('the connection of the datasource no longer exists')
            return service_for_app(app).firebird_event_action(server, {**payload, 'database_target_id': conn['database_target_id']})

    watcher = EventWatcher(
        jobs,
        lambda u, j, d, names: native_events(u, j, d, {'action': 'start', 'names': names}),
        lambda u, j, d, sid: native_events(u, j, d, {'action': 'poll', 'subscription_id': sid}),
        lambda u, j, d, sid: native_events(u, j, d, {'action': 'stop', 'subscription_id': sid}),
        lambda u, j, d: refresh(u, j, d, 'event'), on_error=on_error)
    def deliver_due():
        """Run the alerts and subscriptions that are due, as their owners (docs/ANALYTICS_MODULE.md AN-DLV-05)."""
        from pgadmin.model import db
        with app.app_context():
            delivery_for_app(app, db.session).run_due()

    def tick():
        watcher.run_once()
        deliver_due()
    scheduler = RefreshScheduler(jobs, status, refresh, tick=15.0, on_error=on_error, also=tick)
    app.extensions['cdeadmin_bi_scheduler'] = scheduler
    scheduler.start()
    return scheduler
