##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""The report routes (docs/REPORTING.md phases 3 to 6): the standard templates, reports (generate, edit, regenerate, review, sign-off), sending, groups and schedules.

Registered on the template blueprint by ``routes.init_app``. **Permissions (RP-D8):** ``report.template.edit`` to copy a standard template or apply its update;
``report.send`` to send, confirm a send or manage groups and schedules; ``report.signoff`` to sign a report off. Reading and generating need only the sign-in:
a report holds only data the person could already read. Outward delivery is off until the administrator switches it on (see ``send.py``).
"""

from __future__ import annotations

SEND, SIGNOFF, RECIPIENTS = 'report.send', 'report.signoff', 'report.recipients.approve'
_DOWNLOADS = {'pdf': 'application/pdf', 'docx': 'application/vnd.openxmlformats-officedocument.wordprocessingml.document', 'odt': 'application/vnd.oasis.opendocument.text',
              'md': 'text/markdown; charset=utf-8', 'html': 'text/html; charset=utf-8', 'xlsx': 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
              'csv': 'application/zip'}


def add_routes(app, api, helpers) -> None:
    from flask import Response, jsonify, request
    from flask_security import current_user

    from ..report_delivery import DeliveryProfileRegistry
    from . import standard
    from .model import TemplateError
    from .reports import Reports
    from .schedules import Schedules, auto_send
    from .send import ReportSender, RecipientGroups
    from .sources import ReportSources, display_adapter, journal_adapter
    from .store import ReportStoreError, ReportStoreForbidden, ReportStoreNotFound

    base = '/cdeadmin/reports'
    store, user_id, body, need, guarded, revision, registry, can = (helpers[k] for k in ('store', 'user_id', 'body', 'need', 'guarded', 'revision', 'registry', 'can'))

    def reports() -> Reports:
        found = getattr(app, '_cdeadmin_reports', None)
        if found is None:
            found = app._cdeadmin_reports = Reports(store())
        return found

    def schedules() -> Schedules:
        found = getattr(app, '_cdeadmin_report_schedules', None)
        if found is None:
            found = app._cdeadmin_report_schedules = Schedules(store(), auto_delivery=bool(app.config.get('CDEADMIN_REPORT_AUTO_DELIVERY', False)))
        return found

    def groups() -> RecipientGroups:
        return RecipientGroups(store())

    def sender() -> ReportSender:
        found = getattr(app, '_cdeadmin_report_sender', None)
        if found is None:
            def journal(uid, event):
                from pgadmin.cdeadmin.workspace import activity_hooks
                activity_hooks.report_delivered(uid, event)
            found = app._cdeadmin_report_sender = ReportSender(
                reports(), DeliveryProfileRegistry(app.config.get('CDEADMIN_REPORT_DELIVERY_PROFILES', {})),
                email_enabled=bool(app.config.get('CDEADMIN_REPORT_EMAIL_ENABLED', False)), folder_enabled=bool(app.config.get('CDEADMIN_REPORT_FOLDER_ENABLED', False)),
                folder_root=app.config.get('CDEADMIN_REPORT_FOLDER_ROOT'), journal=journal)
        return found

    def sources(uid: int) -> ReportSources:
        """What this person may read, as the report sources. ``app._cdeadmin_report_sources`` replaces it (tests)."""
        custom = getattr(app, '_cdeadmin_report_sources', None)
        if custom is not None:
            return custom(uid)
        from .routes import assets_provider
        from .preview import NoAccess, SourceUnavailable
        display = connections = principals = journal = health = incidents = backup = None
        try:
            from pgadmin.cdeadmin.design_store.activity_journal import shared_journal
            journal = journal_adapter(shared_journal(), uid)
        except Exception:  # noqa: BLE001
            pass
        try:
            from pgadmin.cdeadmin.work_store.routes import _incidents
            from .sources import incidents_adapter
            incidents = incidents_adapter(_incidents(app), uid, journal=shared_journal())
        except Exception:  # noqa: BLE001
            pass
        try:
            from pgadmin.cdeadmin.estate.records import BackupRecords
            from pgadmin.model import Server
            from .sources import backup_adapter
            found = app.extensions.get('cdeadmin_backup_records')
            if found is None:
                found = app.extensions['cdeadmin_backup_records'] = BackupRecords()
            backup = backup_adapter(found, uid, servers=lambda: [(s.id, s.name) for s in Server.query.filter_by(user_id=uid).all()])
        except Exception:  # noqa: BLE001
            pass
        try:
            from pgadmin.cdeadmin.user_dashboard.routes import definitions_for_user
            connections = lambda: definitions_for_user(uid)  # noqa: E731
        except Exception:  # noqa: BLE001
            pass
        try:
            from pgadmin.cdeadmin.health_reporter.routes import load as health_load
            from pgadmin.cdeadmin.health_reporter.store import HealthStore
            from .sources import health_adapter
            health = health_adapter(HealthStore, health_load)
        except Exception:  # noqa: BLE001
            pass
        try:
            from pgadmin.cdeadmin.workspace.security_authority import SECURITY_AUTHORITY_EXTENSION_KEY
            host = app.extensions.get(SECURITY_AUTHORITY_EXTENSION_KEY)
            if host is not None:
                principals = lambda sid: host.get_principals(sid, None, 'server')  # noqa: E731
        except Exception:  # noqa: BLE001
            pass
        try:
            from pgadmin.cdeadmin.bi_jobs.runner import owner_reader
            from pgadmin.cdeadmin.bi_jobs.service import BIJobService
            from pgadmin.cdeadmin.bi_jobs.cache_engine import CacheEngine
            from pgadmin.cdeadmin.bi_jobs.routes import store_for_app
            from pgadmin.model import db

            def read_job(job_id):
                try:
                    return BIJobService(db.session).get(uid, job_id)
                except Exception as error:  # noqa: BLE001
                    raise NoAccess('you cannot read that Analytics job') if 'forbidden' in type(error).__name__.lower() else SourceUnavailable('the Analytics job is not available')
            display = display_adapter(read_job, owner_reader(app, uid, CacheEngine(store_for_app(app))))
        except Exception:  # noqa: BLE001
            pass
        return ReportSources(assets=assets_provider(registry()), display=display, journal=journal, connections=connections, principals=principals, health=health, incidents=incidents, backup=backup)

    def username() -> str | None:
        try:
            return getattr(current_user, 'username', None)
        except RuntimeError:                                     # a scheduled run has no request
            return None

    def is_admin() -> bool:
        check = getattr(current_user, 'has_role', None)
        try:
            return bool(check('Administrator')) if callable(check) else False
        except Exception:  # noqa: BLE001
            return False

    def known_users() -> frozenset:
        try:
            from pgadmin.model import User
            return frozenset(u.username.casefold() for u in User.query.all() if u.username)
        except Exception:  # noqa: BLE001
            return frozenset()

    def generate_as(uid, template_id, parameters, name):
        src = sources(uid)
        return reports().generate(uid, template_id, parameters, src.provider, charts=src.charts, author=username(), name=name)

    # -- the standard templates ------------------------------------------------------------------------------------------------------------------------------------
    @api.route(base + '/standard', methods=['GET'])
    @helpers['login']
    def list_standard():
        return guarded(lambda: {'items': standard.catalog()})

    @api.route(base + '/standard/<key>/copy', methods=['POST'])
    @helpers['login']
    def copy_standard(key):
        def work():
            need('report.template.edit')
            try:
                content = standard.copy_of(key, body().get('name') or None)
            except KeyError:
                raise ReportStoreNotFound('There is no standard template with that key.') from None
            return store().create(user_id(), content['name'], content, action='copy_standard')
        return guarded(work)

    @api.route(base + '/templates/<template_id>/update-plan', methods=['GET'])
    @helpers['login']
    def update_plan(template_id):
        return guarded(lambda: standard.update_plan(store().get(template_id)['template']))

    @api.route(base + '/templates/<template_id>/apply-update', methods=['POST'])
    @helpers['login']
    def apply_update(template_id):
        def work():
            need('report.template.edit')
            data = body()
            found = store().get(template_id)
            try:
                content = standard.apply_update(found['template'], data.get('choices') or {})
            except ValueError as error:
                raise ReportStoreError(str(error)) from None
            return store().update(user_id(), template_id, content, revision(data))
        return guarded(work)

    # -- templates in Git ---------------------------------------------------------------------------------------------------------------------------------------------
    def git():
        from pathlib import Path
        from .store import default_report_path
        from .templates_git import TemplateGit
        root = getattr(app, '_cdeadmin_report_git_root', None) or Path(default_report_path()).parent / 'git' / 'report-templates'
        return TemplateGit(store(), root)

    @api.route(base + '/templates/<template_id>/git', methods=['GET'])
    @helpers['login']
    def template_git_history(template_id):
        return guarded(lambda: {'items': git().history(template_id)})

    @api.route(base + '/templates/<template_id>/git', methods=['POST'])
    @helpers['login']
    def template_git_save(template_id):
        def work():
            need('report.template.edit')
            return git().save(user_id(), template_id, username())
        return guarded(work)

    @api.route(base + '/templates/<template_id>/git/load', methods=['POST'])
    @helpers['login']
    def template_git_load(template_id):
        def work():
            need('report.template.edit')
            data = body()
            return git().load(user_id(), template_id, data.get('commit'), data.get('name'))
        return guarded(work)

    # -- approved recipients -----------------------------------------------------------------------------------------------------------------------------------------
    @api.route(base + '/recipients', methods=['GET'])
    @helpers['login']
    def approved_recipients():
        return guarded(lambda: dict(sender().approved.get(), can_approve=can(current_user, RECIPIENTS)))

    @api.route(base + '/recipients', methods=['POST'])
    @helpers['login']
    def approve_recipient():
        def work():
            need(RECIPIENTS)
            return sender().approved.add(body().get('kind'), body().get('value'))
        return guarded(work)

    @api.route(base + '/recipients', methods=['DELETE'])
    @helpers['login']
    def unapprove_recipient():
        def work():
            need(RECIPIENTS)
            return sender().approved.remove(request.args.get('kind'), request.args.get('value'))
        return guarded(work)

    # -- who may see a report (RP-RPT: a report is its generator's, plus the people asked to sign it and Administrators) -----------------------------------------------
    def may_see(item) -> bool:
        if str(item.get('owner_id')) == str(user_id()) or is_admin():
            return True
        name = (username() or '').casefold()
        if name and any(str(e.get('name', '')).casefold() == name for e in item.get('signoff') or []):
            return True
        return item.get('status') == 'PENDING' and can(current_user, SIGNOFF)        # a report awaiting sign-off can be read by those who may sign it

    def seen(report_id):
        """The report, or "does not exist": another person's report is not revealed."""
        item = reports().get(report_id)
        if not may_see(item):
            raise ReportStoreNotFound('That report does not exist.')
        return item

    def owned(report_id):
        """The report, for a change: only the person who generated it or an Administrator."""
        item = seen(report_id)
        if str(item.get('owner_id')) != str(user_id()) and not is_admin():
            raise ReportStoreForbidden('Only the person who generated a report changes it.')
        return item

    # -- reports ---------------------------------------------------------------------------------------------------------------------------------------------------------
    def view(item):
        return dict(item, you=user_id(), can_send=can(current_user, SEND), can_sign=can(current_user, SIGNOFF))

    @api.route(base + '/items', methods=['GET'])
    @helpers['login']
    def list_reports():
        return guarded(lambda: {'items': [i for i in reports().list(template_id=request.args.get('template_id'), status=request.args.get('status')) if may_see(i) or may_see(reports().get(i['id']))], 'you': user_id(),
                                'can_send': can(current_user, SEND), 'can_sign': can(current_user, SIGNOFF), 'delivery': sender().options()})

    @api.route(base + '/items', methods=['POST'])
    @helpers['login']
    def generate_report():
        def work():
            data = body()
            return view(generate_as(user_id(), data.get('template_id'), data.get('parameters'), data.get('name')))
        return guarded(work)

    @api.route(base + '/items/<report_id>', methods=['GET'])
    @helpers['login']
    def get_report(report_id):
        return guarded(lambda: view(seen(report_id)))

    @api.route(base + '/items/<report_id>', methods=['DELETE'])
    @helpers['login']
    def delete_report(report_id):
        return guarded(lambda: (owned(report_id), reports().delete(user_id(), report_id, revision()))[1])

    @api.route(base + '/items/<report_id>/events', methods=['GET'])
    @helpers['login']
    def report_events(report_id):
        return guarded(lambda: (seen(report_id), {'items': reports().events(report_id)})[1])

    @api.route(base + '/items/<report_id>/regenerate', methods=['POST'])
    @helpers['login']
    def regenerate(report_id):
        def work():
            data = body()
            owned(report_id)
            only = data.get('only')
            if only is not None and (not isinstance(only, list) or not all(isinstance(k, str) for k in only)):
                raise ReportStoreError('"only" is a list of part keys.')
            src = sources(user_id())
            return view(reports().regenerate(user_id(), report_id, revision(data), src.provider, charts=src.charts, author=username(), only=set(only) if only is not None else None))
        return guarded(work)

    @api.route(base + '/items/<report_id>/parts', methods=['POST'])
    @helpers['login']
    def edit_parts(report_id):
        """One edit to the report: ``edit``/``revert``/``resolve`` a part by key, or ``add``/``edit_written``/``remove``/``move`` a written part."""
        def work():
            data = body()
            owned(report_id)
            r, uid, rev, key = reports(), user_id(), revision(data), data.get('key')
            action = data.get('action')
            if action == 'edit':
                out = r.edit_part(uid, report_id, rev, key, data.get('content'))
            elif action == 'revert':
                out = r.revert_part(uid, report_id, rev, key)
            elif action == 'resolve':
                out = r.resolve_conflict(uid, report_id, rev, key, data.get('choice'))
            elif action == 'add':
                out = r.add_written(uid, report_id, rev, data.get('after'), data.get('kind'), data.get('content'))
            elif action == 'edit_written':
                out = r.edit_written(uid, report_id, rev, key, data.get('content'))
            elif action == 'remove':
                out = r.remove_written(uid, report_id, rev, key)
            elif action == 'move':
                out = r.move_written(uid, report_id, rev, key, int(data.get('delta') or 0))
            else:
                raise ReportStoreError('The edit is one of: edit, revert, resolve, add, edit_written, remove, move.')
            return view(out)
        return guarded(work)

    @api.route(base + '/items/<report_id>/rename', methods=['POST'])
    @helpers['login']
    def rename_report(report_id):
        return guarded(lambda: (owned(report_id), view(reports().rename(user_id(), report_id, revision(body()), body().get('name'))))[1])

    @api.route(base + '/items/<report_id>/status', methods=['POST'])
    @helpers['login']
    def report_status(report_id):
        return guarded(lambda: (owned(report_id), view(reports().set_status(user_id(), report_id, body().get('to'), revision(body()))))[1])

    @api.route(base + '/items/<report_id>/approvers', methods=['POST'])
    @helpers['login']
    def report_approver(report_id):
        return guarded(lambda: (owned(report_id), view(reports().add_approver(user_id(), report_id, revision(body()), body().get('name'), body().get('role') or '')))[1])

    @api.route(base + '/items/<report_id>/sign', methods=['POST'])
    @helpers['login']
    def sign_report(report_id):
        def work():
            seen(report_id)
            data = body()
            out = reports().sign(user_id(), report_id, revision(data), data.get('decision'), username=username(), can_sign=can(current_user, SIGNOFF), is_admin=is_admin(),
                                 note=data.get('note') or '', known_users=known_users())
            result = view(out)
            if out['status'] == 'APPROVED':                       # RP-D14: only a template marked for it, with the server switch on, sends without a person
                try:
                    result['auto_send'] = auto_send(reports(), sender(), schedules(), report_id)
                except Exception as error:  # noqa: BLE001 - the sign-off stands; the reason is the class only
                    result['auto_send'] = {'sent': False, 'problems': ['automatic sending failed (%s)' % type(error).__name__]}
            return result
        return guarded(work)

    @api.route(base + '/items/<report_id>/download/<fmt>', methods=['GET'])
    @helpers['login']
    def download(report_id, fmt):
        try:
            seen(report_id)
            if fmt not in _DOWNLOADS:
                raise ReportStoreError('A download is one of: %s.' % ', '.join(_DOWNLOADS))
            sensitive = request.args.get('include_sensitive') == '1'
            f = sender().render(report_id, [fmt], sensitive)[0]
        except ReportStoreNotFound as error:
            return jsonify(success=0, errormsg=str(error), code=error.code), 404
        except ReportStoreError as error:
            return jsonify(success=0, errormsg=str(error), code=error.code), 400
        return Response(f['data'], mimetype=_DOWNLOADS[fmt], headers={'Content-Disposition': 'attachment; filename="%s"' % f['filename'], 'Cache-Control': 'no-store'})

    # -- sending ---------------------------------------------------------------------------------------------------------------------------------------------------------
    @api.route(base + '/items/<report_id>/send/preview', methods=['POST'])
    @helpers['login']
    def send_preview(report_id):
        return guarded(lambda: (seen(report_id), sender().preview(report_id, body()))[1])

    @api.route(base + '/items/<report_id>/send', methods=['POST'])
    @helpers['login']
    def send_report(report_id):
        return guarded(lambda: (seen(report_id), sender().send(user_id(), report_id, body(), can_send=can(current_user, SEND), request_key=body().get('request_key')))[1])

    @api.route(base + '/items/<report_id>/sends', methods=['GET'])
    @helpers['login']
    def report_sends(report_id):
        return guarded(lambda: (seen(report_id), {'items': sender().log(report_id)})[1])

    @api.route(base + '/sends/<send_id>/confirm', methods=['POST'])
    @helpers['login']
    def confirm_send(send_id):
        return guarded(lambda: sender().confirm(user_id(), send_id, bool(body().get('delivered')), can_send=can(current_user, SEND)))

    @api.route(base + '/delivery', methods=['GET'])
    @helpers['login']
    def delivery_options():
        return guarded(lambda: dict(sender().options(), groups=groups().list(), schedules=schedules().options()))

    @api.route(base + '/groups', methods=['POST'])
    @helpers['login']
    def save_group():
        def work():
            need(SEND)
            return groups().save(user_id(), body().get('name'), body().get('addresses'))
        return guarded(work)

    @api.route(base + '/groups/<name>', methods=['DELETE'])
    @helpers['login']
    def delete_group(name):
        def work():
            need(SEND)
            return groups().delete(name)
        return guarded(work)

    # -- schedules and triggers -----------------------------------------------------------------------------------------------------------------------------------
    @api.route(base + '/schedules', methods=['GET'])
    @helpers['login']
    def list_schedules():
        return guarded(lambda: {'items': schedules().list(), 'options': schedules().options(), 'stale': schedules().stale_drafts(), 'you': user_id()})

    @api.route(base + '/schedules', methods=['POST'])
    @helpers['login']
    def create_schedule():
        def work():
            need(SEND)
            data = body()
            return schedules().create(user_id(), data.get('name'), data.get('template_id'), data.get('definition') or {})
        return guarded(work)

    @api.route(base + '/schedules/<schedule_id>', methods=['PUT'])
    @helpers['login']
    def update_schedule(schedule_id):
        def work():
            need(SEND)
            data = body()
            return schedules().update(user_id(), schedule_id, revision(data), name=data.get('name'), raw=data.get('definition'), enabled=data.get('enabled'))
        return guarded(work)

    @api.route(base + '/schedules/<schedule_id>', methods=['DELETE'])
    @helpers['login']
    def delete_schedule(schedule_id):
        def work():
            need(SEND)
            return schedules().delete(user_id(), schedule_id, revision())
        return guarded(work)

    @api.route(base + '/schedules/<schedule_id>/run', methods=['POST'])
    @helpers['login']
    def run_schedule(schedule_id):
        """Run now, as the person who set it up, and only if that is the caller: a draft, never a send."""
        def work():
            need(SEND)
            found = schedules().get(schedule_id)
            if found['owner_id'] != user_id():
                raise ReportStoreForbidden('A schedule is run by the person who set it up.')
            return schedules().run(schedule_id, generate_as)
        return guarded(work)

    def start_scheduler():
        """Run due schedules while the application is open (every minute). Off in tests; ``CDEADMIN_REPORT_SCHEDULER`` overrides."""
        import sys
        from .schedules import ReportScheduler
        if getattr(app, '_cdeadmin_report_scheduler', None) is not None:
            return app._cdeadmin_report_scheduler
        runner = ReportScheduler(schedules(), generate_as, housekeeping=lambda: sender().purge_log(), on_error=lambda error: app.logger.warning('report schedule run failed (%s)', type(error).__name__))
        app._cdeadmin_report_scheduler = runner
        runner.start()
        return runner
    app._cdeadmin_report_start_scheduler = start_scheduler
    if app.config.get('CDEADMIN_REPORT_SCHEDULER', not app.testing and 'pytest' not in __import__('sys').modules):
        start_scheduler()
    app._cdeadmin_report_generate = generate_as

    def incident_resolved(incident):
        """The incident record calls this when an incident is resolved: every matching enabled trigger makes a draft, as the person who set it up (RP-D28). The incident's own
        owner is the person the draft is for; the trigger filters read severity, project, connection and asset."""
        return schedules().emit('incident_resolved', {'severity': incident['severity'], 'project': incident['project'], 'connection': incident['server_id'] or '', 'asset': incident['asset'],
                                                      'incident_owner': incident['owner_id'], 'incident': incident['id']}, generate_as)
    app._cdeadmin_incident_resolved = incident_resolved

    def incident_report(uid, incident):
        """The draft Incident report for one incident (PM-REP), as the person asking: Reporting's own Incident report template (copied from the standard one by someone who may
        edit templates, if there is none yet) filled from the record. A draft only; nothing is sent."""
        template = next((t for t in store().list() if t['name'] == 'Incident report'), None)
        if template is None:
            if not can(current_user, 'report.template.edit'):
                raise ReportStoreForbidden('There is no Incident report template yet. Someone who may edit report templates copies the standard Incident report once.')
            content = standard.copy_of('incident', 'Incident report')
            template = store().create(uid, content['name'], content, action='copy_standard')
        made = generate_as(uid, template['id'], {'incident': incident['id']}, 'Incident report: %s' % incident['title'][:80])
        return {'report_id': made['id'], 'name': made.get('name'), 'status': made.get('status')}
    app._cdeadmin_incident_report = incident_report
    app._cdeadmin_report_schedules_factory = schedules
    app._cdeadmin_report_auto_send = lambda report_id: auto_send(reports(), sender(), schedules(), report_id)
