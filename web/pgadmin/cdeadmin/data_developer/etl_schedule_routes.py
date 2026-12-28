##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Routes of scheduled pipelines (docs/DATA_DEVELOPER.md DD-ETL): ``/cdeadmin/data_developer/etl/schedule/...``. Authorising needs ``dd.etl.schedule``; running now needs ``dd.etl.run``."""

from __future__ import annotations

from . import etl, etl_schedule as es, etl_store

SCHEDULE = 'dd.etl.schedule'
RUN = 'dd.etl.run'
EXTENSION = 'cdeadmin_etl_schedule_service'


def build(app, endpoint_service, report_scheduler):
    """The schedule service on the report scheduler's key authority, or None where that is not configured."""
    if report_scheduler is None:
        return None
    from . import routes
    from .etl_routes import run_definition
    scheduler = es.PipelineScheduler(endpoint_service, report_scheduler.security_service, report_scheduler.key_ring, lease_seconds=report_scheduler.lease_seconds,
                                     max_lateness_seconds=report_scheduler.max_lateness_seconds)
    repository = es.ScheduleRepository()
    service = es.ScheduleService(scheduler, repository, etl_store.shared_store, lambda owner, store, pid, version, definition, trigger: run_definition(app, owner, store, pid, version, definition, trigger),
                                 lambda row: routes.forced_resolver(es.delegated_resolver(scheduler, row)))
    scheduler.on_expired = lambda row: service._pause(row, 'delegation_expired')
    service.worker = es.PipelineWorker(scheduler, service)
    from pgadmin.cdeadmin.report_scheduler import register_companion
    register_companion(app, 'etl_schedules', service.worker.run_once)
    return service


def init_app(app, endpoint_service=None, report_scheduler=None, service=None):
    from flask import Blueprint, jsonify, request
    from flask_security import current_user
    from pgadmin.user_login_check import pga_login_required

    if EXTENSION in app.extensions:
        return app.extensions[EXTENSION]
    made = service if service is not None else build(app, endpoint_service, report_scheduler)
    app.extensions[EXTENSION] = made
    api = Blueprint('cdeadmin_etl_schedule', __name__)
    base = '/cdeadmin/data_developer/etl/schedule'

    def holds(permission):
        check = getattr(current_user, 'has_permission', None)
        try:
            return bool(check(permission)) if callable(check) else False
        except Exception:  # noqa: BLE001
            return False

    def fail(message, status=400):
        return jsonify(success=0, errormsg=str(message)), status

    def body():
        data = request.get_json(silent=True)
        return data if isinstance(data, dict) else {}

    def guarded(permission, work):
        if permission and not holds(permission):
            return fail('You do not have the permission this needs (%s).' % permission, 403)
        if made is None:
            return fail('Unattended runs are not available: the worker key authority is not configured.', 503)
        data = body()
        try:
            return jsonify(success=1, data=work(data, int(current_user.id)))
        except (es.ScheduleRefused, etl.PipelineRefused, etl_store.StoreRefused) as error:
            return fail(error)
        except Exception as error:  # noqa: BLE001 - the report scheduler's refusals are written to be shown; anything else is named by class only
            if type(error).__module__.startswith('pgadmin.cdeadmin.report_scheduler'):
                return fail(error)
            return fail('The request could not be carried out (%s).' % type(error).__name__, 500)

    @api.route(base + '/get', methods=['POST'])
    @pga_login_required
    def get():
        data = body()
        if made is None:
            return jsonify(success=1, data={'available': False, 'schedule': None, 'can_schedule': holds(SCHEDULE), 'can_run': holds(RUN)})
        return guarded(None, lambda d, owner: {'available': True, 'schedule': made.get(owner, str(d.get('id') or '')), 'can_schedule': holds(SCHEDULE), 'can_run': holds(RUN)})

    @api.route(base + '/authorize', methods=['POST'])
    @pga_login_required
    def authorize():
        from pgadmin.cdeadmin.workspace.security_authority import _resolve_server_record
        return guarded(SCHEDULE, lambda d, owner: {'schedule': made.authorize(owner, str(d.get('id') or ''), d.get('schedule'), d.get('days'), d.get('acknowledged'), d.get('typed'), _resolve_server_record)})

    @api.route(base + '/pause', methods=['POST'])
    @pga_login_required
    def pause():
        return guarded(SCHEDULE, lambda d, owner: {'schedule': made.pause(owner, str(d.get('id') or ''))})

    @api.route(base + '/resume', methods=['POST'])
    @pga_login_required
    def resume():
        return guarded(SCHEDULE, lambda d, owner: {'schedule': made.resume(owner, str(d.get('id') or ''))})

    @api.route(base + '/revoke', methods=['POST'])
    @pga_login_required
    def revoke():
        return guarded(SCHEDULE, lambda d, owner: {'schedule': made.revoke(owner, str(d.get('id') or ''))})

    @api.route(base + '/remove', methods=['POST'])
    @pga_login_required
    def remove():
        return guarded(SCHEDULE, lambda d, owner: made.remove(owner, str(d.get('id') or '')))

    @api.route(base + '/run_now', methods=['POST'])
    @pga_login_required
    def run_now():
        return guarded(RUN, lambda d, owner: {'schedule': made.run_now(owner, str(d.get('id') or ''))})

    app.register_blueprint(api)
    return made
