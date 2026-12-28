##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Routes of unattended runs (docs/DATA_DEVELOPER.md DD-ETL, DD-CDC, DD-REP): ``/cdeadmin/data_developer/{etl,cdc,replication}/schedule/...``. Authorising, pausing, resuming, revoking and removing need the kind's schedule
permission; running one occurrence now needs the permission to run that kind (a replication observation has none beyond the schedule key)."""

from __future__ import annotations

from . import etl_schedule as es, etl_store

KINDS = {
    'pipeline': {'base': '/cdeadmin/data_developer/etl/schedule', 'schedule': 'dd.etl.schedule', 'run': 'dd.etl.run'},
    'capture': {'base': '/cdeadmin/data_developer/cdc/schedule', 'schedule': 'dd.cdc.schedule', 'run': 'dd.cdc.run'},
    'replication': {'base': '/cdeadmin/data_developer/replication/schedule', 'schedule': 'dd.repl.schedule', 'run': 'dd.repl.schedule'},
}
EXTENSION = 'cdeadmin_dd_schedule_services'


def build(app, endpoint_service, report_scheduler):
    """``{kind: ScheduleService}`` on the report scheduler's key authority and one worker, or None where that is not configured."""
    if report_scheduler is None:
        return None
    from . import routes
    from .etl_routes import run_definition
    from .schedule_kinds import CaptureKind, ReplicationKind
    scheduler = es.PipelineScheduler(endpoint_service, report_scheduler.security_service, report_scheduler.key_ring, lease_seconds=report_scheduler.lease_seconds,
                                     max_lateness_seconds=report_scheduler.max_lateness_seconds)
    repository = es.ScheduleRepository()
    forced = lambda row: routes.forced_resolver(es.delegated_resolver(scheduler, row))      # noqa: E731
    kinds = [es.PipelineKind(etl_store.shared_store, lambda owner, store, pid, version, definition, trigger: run_definition(app, owner, store, pid, version, definition, trigger)),
             CaptureKind(app), ReplicationKind(app)]
    services = {k.name: es.ScheduleService(scheduler, repository, k, forced) for k in kinds}
    from . import dd_attention
    for service in services.values():
        service.on_change = lambda row, removed=False: dd_attention.sync_schedule(app, row.user_id, row, removed)
    scheduler.on_expired = lambda row: services[row.kind]._pause(row, 'delegation_expired')
    worker = es.PipelineWorker(scheduler, services)
    from pgadmin.cdeadmin.report_scheduler import register_companion
    register_companion(app, 'dd_schedules', worker.run_once)
    return services


def init_app(app, endpoint_service=None, report_scheduler=None, services=None):
    from flask import Blueprint, jsonify, request
    from flask_security import current_user
    from pgadmin.user_login_check import pga_login_required

    if EXTENSION in app.extensions:
        return app.extensions[EXTENSION]
    made = services if services is not None else build(app, endpoint_service, report_scheduler)
    app.extensions[EXTENSION] = made

    def holds(permission):
        check = getattr(current_user, 'has_permission', None)
        try:
            return bool(check(permission)) if callable(check) else False
        except Exception:  # noqa: BLE001
            return False

    def fail(message, status=400):
        return jsonify(success=0, errormsg=str(message)), status

    def register(kind, spec):
        service_of = (lambda: made.get(kind)) if made else (lambda: None)
        api = Blueprint('cdeadmin_dd_schedule_' + kind, __name__)
        base, SCHEDULE, RUN = spec['base'], spec['schedule'], spec['run']

        def guarded(permission, work):
            if permission and not holds(permission):
                return fail('You do not have the permission this needs (%s).' % permission, 403)
            service = service_of()
            if service is None:
                return fail('Unattended runs are not available: the worker key authority is not configured.', 503)
            data = request.get_json(silent=True)
            try:
                return jsonify(success=1, data=work(service, data if isinstance(data, dict) else {}, int(current_user.id)))
            except Exception as error:  # noqa: BLE001 - refusals are written to be shown; anything else is named by class only
                if type(error).__name__ in es.SHOWN or isinstance(error, es.ScheduleRefused) or type(error).__module__.startswith('pgadmin.cdeadmin.report_scheduler'):
                    return fail(error)
                return fail('The request could not be carried out (%s).' % type(error).__name__, 500)

        def subject(d):
            return str(d.get('id') or '')

        @api.route(base + '/get', methods=['POST'], endpoint='get')
        @pga_login_required
        def get():
            if service_of() is None:
                return jsonify(success=1, data={'available': False, 'schedule': None, 'can_schedule': holds(SCHEDULE), 'can_run': holds(RUN)})
            return guarded(None, lambda sv, d, owner: {'available': True, 'schedule': sv.get(owner, subject(d)), 'can_schedule': holds(SCHEDULE), 'can_run': holds(RUN), **limits(owner, d)})

        def limits(owner, d):
            """A replication schedule has a lag limit of its own beside the server's (the page's): ``lag`` says both, and the default."""
            if kind != 'replication':
                return {}
            from . import repl_history as rh, repl_routes, repl_store
            store = repl_store.shared_store()
            return {'lag': {'schedule': store.lag_seconds(owner, repl_routes.schedule_key(subject(d)), None), 'server': store.lag_seconds(owner, '%s:' % subject(d), rh.DEFAULT_LAG_SECONDS)}}

        if kind == 'replication':
            @api.route(base + '/limit', methods=['POST'], endpoint='limit')
            @pga_login_required
            def limit():
                def work(sv, d, owner):
                    from . import repl_routes, repl_store
                    if sv.get(owner, subject(d)) is None:
                        raise es.ScheduleRefused('That server has no schedule.')
                    store = repl_store.shared_store()
                    if d.get('lag_seconds') in (None, ''):
                        store.clear_lag_seconds(owner, repl_routes.schedule_key(subject(d)))
                    else:
                        store.set_lag_seconds(owner, repl_routes.schedule_key(subject(d)), repl_routes.check_limit(d['lag_seconds']))
                    return limits(owner, d)
                return guarded(SCHEDULE, work)

        @api.route(base + '/authorize', methods=['POST'], endpoint='authorize')
        @pga_login_required
        def authorize():
            from pgadmin.cdeadmin.workspace.security_authority import _resolve_server_record
            return guarded(SCHEDULE, lambda sv, d, owner: {'schedule': sv.authorize(owner, subject(d), d.get('schedule'), d.get('days'), d.get('acknowledged'), d.get('typed'), _resolve_server_record, d.get('name'))})

        for action, method in (('pause', 'pause'), ('resume', 'resume'), ('revoke', 'revoke')):
            def make(method=method):
                @pga_login_required
                def view():
                    return guarded(SCHEDULE, lambda sv, d, owner: {'schedule': getattr(sv, method)(owner, subject(d))})
                return view
            api.add_url_rule(base + '/' + action, endpoint=action, view_func=make(), methods=['POST'])

        @api.route(base + '/remove', methods=['POST'], endpoint='remove')
        @pga_login_required
        def remove():
            def work(sv, d, owner):
                made = sv.remove(owner, subject(d))
                if kind == 'replication':                                                                         # the schedule's own lag limit goes with it
                    from . import repl_routes, repl_store
                    repl_store.shared_store().clear_lag_seconds(owner, repl_routes.schedule_key(subject(d)))
                return made
            return guarded(SCHEDULE, work)

        @api.route(base + '/run_now', methods=['POST'], endpoint='run_now')
        @pga_login_required
        def run_now():
            return guarded(RUN, lambda sv, d, owner: {'schedule': sv.run_now(owner, subject(d))})

        app.register_blueprint(api)

    for kind, spec in KINDS.items():
        register(kind, spec)
    return made
