##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""The asset registry's HTTP API (docs/PROJECT_MANAGER.md section 7). Every route needs a signed-in user;
a change is recorded against that user. Nothing here sends data anywhere: an export is a download the person asks for."""

from __future__ import annotations

import re

_FILENAME = re.compile(r'[^A-Za-z0-9._-]+')


def _registry(app):
    from .assets import AssetRegistry
    registry = getattr(app, '_cdeadmin_asset_registry', None)
    if registry is None:
        registry = AssetRegistry()
        app._cdeadmin_asset_registry = registry
    return registry


def _incidents(app):
    from .incidents import Incidents
    found = getattr(app, '_cdeadmin_incidents', None)
    if found is None:
        journal = None
        try:
            from pgadmin.cdeadmin.design_store.activity_journal import shared_journal
            journal = shared_journal()
        except Exception:  # noqa: BLE001 - the incident's own entries stand alone
            pass
        found = app._cdeadmin_incidents = Incidents(on_resolved=lambda incident: getattr(app, '_cdeadmin_incident_resolved', lambda _i: [])(incident), journal=journal)
        from .access import Access
        found.access = app._cdeadmin_access = getattr(app, '_cdeadmin_access', None) or Access(found.store)
    return found


def _kept(app, name, factory):
    """One of the support stores of this application (``app._cdeadmin_<name>`` replaces it, as the tests do). ``factory(store, access)`` makes it."""
    key = '_cdeadmin_' + name
    found = getattr(app, key, None)
    if found is None:
        found = factory(_incidents(app).store, _access(app))
        setattr(app, key, found)
    return found


def _access(app):
    """Who may see and change what, and the shares (access.py), over the same store as the incidents."""
    from .access import Access
    found = getattr(app, '_cdeadmin_access', None)
    if found is None:
        found = app._cdeadmin_access = Access(_incidents(app).store)
    incidents = _incidents(app)
    if incidents.access is None:
        incidents.access = found
    return found


def _work_items(app):
    from .work_items import WorkItems
    return _kept(app, 'work_items', lambda store, access: WorkItems(store, access=access))


def _people(app):
    from .people import People
    return _kept(app, 'people', lambda store, access: People(store))


def _runbooks(app):
    from .support import Runbooks
    return _kept(app, 'runbooks', lambda store, access: Runbooks(store, access=access))


def _trackers(app):
    from .trackers import TrackerLinks
    hosts = tuple(h.strip() for h in str(app.config.get('CDEADMIN_TRACKER_HOSTS', '') or '').split(',') if h.strip())
    return _kept(app, 'trackers', lambda store, access: TrackerLinks(store, access=access, extra_hosts=hosts))


def _runbook_docs(app):
    from .runbook_docs import RunbookDocs
    return _kept(app, 'runbook_docs', lambda store, access: RunbookDocs(store, access=access))


def _planning(app):
    from .planning import Planning
    return _kept(app, 'planning', lambda store, access: Planning(store, access=access))


def _rotations(app):
    from .rotations import Rotations
    return _kept(app, 'rotations', lambda store, access: Rotations(store, access=access))


def _escalations(app):
    from .rotations import Escalations

    def make(store, access):
        def note(user_id, incident_id, text):
            _incidents(app).add_note(user_id, incident_id, text)
        return Escalations(store, _rotations(app), access=access, note=note, manual=lambda uid, at: _on_call(app).now(uid, at))
    return _kept(app, 'escalations', make)


def _on_call(app):
    from .support import OnCall

    def make(store, access):
        found = OnCall(store, access=access)
        found.rotations = _rotations(app)
        return found
    return _kept(app, 'on_call', make)


def _handover(app):
    from .support import Handover
    return _kept(app, 'handover', lambda store, access: Handover(store, access=access))


def read_people_source(app, user_id, source) -> list:
    """The rows of a database people source, read through the person's own connection (``pm_people_read``). ``app._cdeadmin_people_reader`` replaces the reading, as the tests do."""
    from .store import WorkStoreError, WorkStoreNotFound
    if source['kind'] != 'database':
        raise WorkStoreError('Only a database source is read here; send the rows of a file source to its plan.')
    columns = sorted({c for c in source['mapping'].values() if c})
    reader = getattr(app, '_cdeadmin_people_reader', None)
    if reader is None:
        def reader(uid, server_id, obj, cols):
            from pgadmin.cdeadmin.workspace.service import service_for_app
            from pgadmin.model import Server
            server = Server.query.filter_by(id=int(server_id), user_id=uid).first()
            if server is None:
                raise WorkStoreNotFound('That connection was not found among yours.')
            return service_for_app(app).bi_action(server, 'pm_people_read', {'object': obj, 'columns': cols})['rows']
    try:
        return reader(user_id, source['connection_ref'], source['object_name'], columns)
    except (WorkStoreError, KeyError):
        raise
    except Exception as error:  # noqa: BLE001 - the connection's own words, never a stack
        raise WorkStoreError('The source could not be read: %s' % str(error)[:300]) from None


def _schedules(app):
    """The scheduler with the Project Manager's chores. The loop is started by the host (``CDEADMIN_WORK_SCHEDULER``), never by building this."""
    found = getattr(app, '_cdeadmin_schedules', None)
    if found is not None:
        return found
    from .scheduler import Schedules

    def asset_reminders(uid, _target):
        from pgadmin.cdeadmin.user_dashboard.routes import _feed
        with app.app_context():
            done = _registry(app).post_reminders(_feed(app), uid)
        return '%d posted, %d cleared' % (done['posted'], done['cleared'])

    def version_reminders(uid, _target):
        from pgadmin.cdeadmin.user_dashboard.routes import _feed
        from .system_checks import SystemChecks
        with app.app_context():
            done = SystemChecks(_registry(app)).post_reminders(_feed(app), uid)
        return '%d posted, %d cleared' % (done['posted'], done['cleared'])

    def tracker_refresh(uid, _target):
        done = _trackers(app).refresh_all(uid)
        return '%d refreshed, %d could not be read' % (done['refreshed'], done['failed'])

    def asset_checks(uid, target):
        states = _asset_states(app)
        ids = [target] if target else [s['asset_id'] for s in states.states(uid)]
        with app.app_context():
            answers = states.start_many(uid, ids) if ids else []
        up = sum(1 for a in answers if a.get('state') == 'connected')
        return '%d of %d up' % (up, len(answers))

    def people_sync(uid, target):
        people = _people(app)
        with app.app_context():
            rows = read_people_source(app, uid, people.source(target))
        plan = people.plan(target, rows)
        done = people.apply(target, plan)
        return '%d added, %d updated, %d made inactive, %d skipped' % (done['added'], done['updated'], done['deactivated'], done['skipped'])
    found = app._cdeadmin_schedules = Schedules(_incidents(app).store, {'asset_reminders': asset_reminders, 'asset_checks': asset_checks, 'people_sync': people_sync, 'version_reminders': version_reminders, 'tracker_refresh': tracker_refresh})
    return found


def _asset_states(app):
    """Database assets and their connections' live state. The connections are the Data Manager's, with the opener its AI broker provides where one is installed."""
    def tools():
        from pgadmin.cdeadmin.ai_governance.routes import tools_for
        return tools_for(app)
    from .asset_state import AssetStates
    return _kept(app, 'asset_states', lambda store, access: AssetStates(store, connections=tools, access=access))


def dashboard_summary(app, user_id):
    """What the Open incidents and On call tiles show: the person's open incidents (worst first), their follow-ups that are overdue or due soon, and who is on call now."""
    rank = {'critical': 0, 'high': 1, 'medium': 2, 'low': 3}
    opened = sorted(_incidents(app).list(user_id, state='open'), key=lambda i: (rank.get(i['severity'], 9), i['started_at']))
    return {'incidents': {'open': len(opened), 'items': [{'id': i['id'], 'title': i['title'], 'severity': i['severity'], 'state': i['state'], 'started_at': i['started_at']} for i in opened[:5]],
                          'follow_ups': _work_items(app).attention(user_id)},
            'on_call': _on_call(app).now(user_id)}


def incident_alert_acknowledged(app, user_id, alert_ref, title, severity='medium', server_id=None, asset=''):
    """What an alert source calls when a person acknowledges an alert: an incident starts (PM-D8) unless one is already open for it. Never raises into the caller."""
    try:
        return _incidents(app).from_alert(user_id, alert_ref, title, severity=severity, server_id=server_id, asset=asset)
    except Exception:  # noqa: BLE001 - acknowledging the alert has succeeded either way
        app.logger.warning('an incident could not be started from an acknowledged alert')
        return None


def init_app(app) -> None:
    """Register the blueprint (idempotent)."""
    from flask import Blueprint, Response, jsonify, request
    from flask_security import current_user
    from pgadmin.user_login_check import pga_login_required

    from .access import NoAccess, holds
    from .store import WorkStoreConflict, WorkStoreError, WorkStoreNotFound

    if 'cdeadmin_work_assets' in app.blueprints:
        return
    api = Blueprint('cdeadmin_work_assets', __name__)
    base = '/cdeadmin/work'
    if app.config.get('CDEADMIN_WORK_SCHEDULER'):                     # off unless the host asks: a loop that runs people's chores is started on purpose
        _schedules(app).start()

    # What may carry attachments (docs/ATTACHMENTS.md, section 3): an asset, and the person's own incidents and work items. An owner id that is not the signed-in
    # person's own reads as absent, so one person cannot attach to or read another's record (PM-D6).
    try:
        from pgadmin.cdeadmin import attachments_api

        def _mine(table):
            def exists(owner_id):
                try:
                    me = int(current_user.id)
                    return bool(_incidents(app).store.run(lambda c: c.execute('SELECT 1 FROM %s WHERE id = ? AND owner_id = ?' % table, (str(owner_id), me)).fetchone()))
                except Exception:  # noqa: BLE001 - unreadable is absent
                    return False
            return exists

        def _asset_exists(owner_id):
            try:
                _registry(app).get_asset(owner_id)
                return True
            except Exception:  # noqa: BLE001
                return False
        attachments_api.register_owner('pm.asset', _asset_exists)
        attachments_api.register_owner('pm.incident', _mine('incident'))
        attachments_api.register_owner('pm.work_item', _mine('work_item'))
    except Exception:  # noqa: BLE001 - the module still works without attachments
        pass

    def user_id():
        return int(current_user.id)

    def body():
        data = request.get_json(silent=True)
        return data if isinstance(data, dict) else {}

    def guarded(work):
        """Run ``work``; turn the store's refusals into answers a person can read."""
        try:
            return jsonify(success=1, data=work())
        except WorkStoreNotFound as error:
            return jsonify(success=0, errormsg=str(error), code=error.code), 404
        except WorkStoreConflict as error:
            return jsonify(success=0, errormsg=str(error), code=error.code), 409
        except NoAccess as error:
            return jsonify(success=0, errormsg=str(error), code=error.code), 403
        except WorkStoreError as error:
            return jsonify(success=0, errormsg=str(error), code=error.code), 400

    def gate(permission):
        """Refuse unless the signed-in user holds the capability (access.py). Applied under ``pga_login_required``."""
        def decorate(function):
            from functools import wraps

            @wraps(function)
            def checked(*args, **kwargs):
                if not holds(current_user, permission):
                    return jsonify(success=0, errormsg='You do not have the permission this needs (%s).' % permission, code='work_store_forbidden'), 403
                return function(*args, **kwargs)
            return checked
        return decorate

    def number(name, default):
        raw = request.args.get(name)
        if raw is None:
            return default
        try:
            return int(raw)
        except ValueError:
            raise WorkStoreError('%s is a whole number.' % name)

    def flag(name):
        return request.args.get(name, '').lower() in ('1', 'true', 'yes')

    # -- types ----------------------------------------------------------------------------------------------
    @api.route(base + '/asset_types', methods=['GET'])
    @pga_login_required
    def list_types():
        return guarded(lambda: _registry(app).list_types())

    @api.route(base + '/asset_types', methods=['POST'])
    @pga_login_required
    @gate('pm.assets.types')
    def create_type():
        data = body()
        return guarded(lambda: _registry(app).create_type(data.get('name'), data.get('fields'), data.get('description', '')))

    @api.route(base + '/asset_types/<type_id>', methods=['GET'])
    @pga_login_required
    def get_type(type_id):
        return guarded(lambda: _registry(app).get_type(type_id))

    @api.route(base + '/asset_types/<type_id>', methods=['PUT'])
    @pga_login_required
    @gate('pm.assets.types')
    def update_type(type_id):
        data = body()
        return guarded(lambda: _registry(app).update_type(
            type_id, name=data.get('name'), description=data.get('description'), fields=data.get('fields'),
            expected_version=data.get('expected_version')))

    @api.route(base + '/asset_types/<type_id>', methods=['DELETE'])
    @pga_login_required
    @gate('pm.assets.types')
    def delete_type(type_id):
        def work():
            _registry(app).delete_type(type_id)
            return {'deleted': type_id}
        return guarded(work)

    # -- assets -----------------------------------------------------------------------------------------------
    @api.route(base + '/asset_types/<type_id>/assets', methods=['GET'])
    @pga_login_required
    def list_assets(type_id):
        filters = {key[len('filter.'):]: value for key, value in request.args.items() if key.startswith('filter.')}
        return guarded(lambda: _registry(app).list_assets(
            type_id, query=request.args.get('query'), status=request.args.get('status'), filters=filters or None,
            sort=request.args.get('sort', 'name'), descending=flag('descending'), limit=number('limit', 100),
            offset=number('offset', 0), include_deleted=flag('include_deleted')))

    @api.route(base + '/asset_types/<type_id>/assets', methods=['POST'])
    @pga_login_required
    def create_asset(type_id):
        data = body()
        return guarded(lambda: _registry(app).create_asset(user_id(), type_id, data.get('name'), data.get('values')))

    @api.route(base + '/assets/due', methods=['GET'])
    @pga_login_required
    def due_assets():
        return guarded(lambda: _registry(app).due_assets(
            within_days=number('within_days', None)))

    @api.route(base + '/assets/reminders/refresh', methods=['POST'])
    @pga_login_required
    def refresh_reminders():
        from pgadmin.cdeadmin.user_dashboard.routes import _feed
        return guarded(lambda: _registry(app).post_reminders(_feed(app), user_id()))

    @api.route(base + '/assets/<asset_id>', methods=['GET'])
    @pga_login_required
    def get_asset(asset_id):
        return guarded(lambda: _registry(app).get_asset(asset_id))

    @api.route(base + '/assets/<asset_id>', methods=['PUT'])
    @pga_login_required
    def update_asset(asset_id):
        data = body()
        return guarded(lambda: _registry(app).update_asset(
            user_id(), asset_id, name=data.get('name'), values=data.get('values'),
            expected_version=data.get('expected_version')))

    @api.route(base + '/assets/<asset_id>', methods=['DELETE'])
    @pga_login_required
    def delete_asset(asset_id):
        return guarded(lambda: _registry(app).delete_asset(
            user_id(), asset_id, expected_version=number('expected_version', None)))

    @api.route(base + '/assets/<asset_id>/restore', methods=['POST'])
    @pga_login_required
    def restore_asset(asset_id):
        return guarded(lambda: _registry(app).restore_asset(user_id(), asset_id))

    @api.route(base + '/assets/<asset_id>/purge', methods=['POST'])
    @pga_login_required
    def purge_asset(asset_id):
        def work():
            _registry(app).purge_asset(asset_id)
            return {'purged': asset_id}
        return guarded(work)

    @api.route(base + '/assets/<asset_id>/history', methods=['GET'])
    @pga_login_required
    def asset_history(asset_id):
        return guarded(lambda: _registry(app).history(asset_id, limit=number('limit', 200)))

    @api.route(base + '/assets/<asset_id>/relationships', methods=['GET'])
    @pga_login_required
    def asset_relationships(asset_id):
        return guarded(lambda: _registry(app).relationships(asset_id))

    @api.route(base + '/assets/<asset_id>/restore_version', methods=['POST'])
    @pga_login_required
    def restore_version(asset_id):
        data = body()
        return guarded(lambda: _registry(app).restore_version(
            user_id(), asset_id, data.get('version'), expected_version=data.get('expected_version')))

    # -- bulk change ----------------------------------------------------------------------------------------------
    @api.route(base + '/asset_types/<type_id>/bulk/preview', methods=['POST'])
    @pga_login_required
    def bulk_preview(type_id):
        data = body()
        return guarded(lambda: _registry(app).bulk_preview(type_id, data.get('asset_ids') or [], data.get('values')))

    @api.route(base + '/asset_types/<type_id>/bulk/apply', methods=['POST'])
    @pga_login_required
    def bulk_apply(type_id):
        data = body()
        return guarded(lambda: _registry(app).bulk_apply(
            user_id(), type_id, data.get('asset_ids') or [], data.get('values'),
            expected_versions=data.get('expected_versions')))

    # -- CSV ----------------------------------------------------------------------------------------------------------
    @api.route(base + '/asset_types/<type_id>/export.csv', methods=['GET'])
    @pga_login_required
    def export_csv(type_id):
        try:
            registry = _registry(app)
            atype = registry.get_type(type_id)
            text = registry.export_csv(type_id, include_deleted=flag('include_deleted'))
        except WorkStoreNotFound as error:
            return jsonify(success=0, errormsg=str(error), code=error.code), 404
        except WorkStoreError as error:
            return jsonify(success=0, errormsg=str(error), code=error.code), 400
        name = _FILENAME.sub('_', atype['name']).strip('_') or 'assets'
        # A byte order mark so a spreadsheet reads the text as UTF-8.
        return Response('﻿' + text, mimetype='text/csv; charset=utf-8', headers={
            'Content-Disposition': 'attachment; filename="%s.csv"' % name, 'Cache-Control': 'no-store'})

    @api.route(base + '/asset_types/<type_id>/export.xlsx', methods=['GET'])
    @pga_login_required
    def export_xlsx(type_id):
        try:
            registry = _registry(app)
            atype = registry.get_type(type_id)
            data = registry.export_xlsx(type_id, include_deleted=flag('include_deleted'))
        except WorkStoreNotFound as error:
            return jsonify(success=0, errormsg=str(error), code=error.code), 404
        except WorkStoreError as error:
            return jsonify(success=0, errormsg=str(error), code=error.code), 400
        name = _FILENAME.sub('_', atype['name']).strip('_') or 'assets'
        return Response(data, mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet', headers={
            'Content-Disposition': 'attachment; filename="%s.xlsx"' % name, 'Cache-Control': 'no-store'})

    @api.route(base + '/import/workbook', methods=['POST'])
    @pga_login_required
    def import_workbook():
        """Read an XLSX or ODS the person chose (base64 in ``workbook``) and answer with its sheets and the chosen sheet (default: the first visible one) as CSV text, which the
        ordinary import preview and apply then take. Values only: no formula is evaluated. Nothing is written."""
        def work():
            import base64
            import binascii
            from pgadmin.cdeadmin.spreadsheet import SpreadsheetError, read_workbook, sheet_to_csv
            data = body()
            try:
                raw = base64.b64decode(data.get('workbook') or '', validate=True)
                book = read_workbook(raw)
            except (binascii.Error, ValueError) as error:
                from pgadmin.cdeadmin.work_store.store import WorkStoreError
                raise WorkStoreError(str(error) if isinstance(error, SpreadsheetError) else 'The file could not be read.')
            wanted = data.get('sheet')
            sheets = book['sheets']
            chosen = next((s for s in sheets if s['name'] == wanted), None) if wanted else next((s for s in sheets if not s['hidden'] and s['rows']), sheets[0] if sheets else None)
            if chosen is None:
                from pgadmin.cdeadmin.work_store.store import WorkStoreError
                raise WorkStoreError('The workbook has no sheet of that name.' if wanted else 'The workbook has no sheets.')
            return {'format': book['format'], 'formulas': book['formulas'], 'sheet': chosen['name'], 'csv': sheet_to_csv(chosen['rows']),
                    'sheets': [{'name': s['name'], 'rows': len(s['rows']), 'hidden': s['hidden']} for s in sheets]}
        return guarded(work)

    @api.route(base + '/asset_types/<type_id>/import/preview', methods=['POST'])
    @pga_login_required
    def import_preview(type_id):
        data = body()
        return guarded(lambda: _registry(app).import_preview(
            type_id, data.get('csv'), data.get('mapping'), data.get('key_column'), data.get('date_format')))

    @api.route(base + '/asset_types/<type_id>/import/apply', methods=['POST'])
    @pga_login_required
    def import_apply(type_id):
        data = body()
        return guarded(lambda: _registry(app).import_apply(
            user_id(), type_id, data.get('csv'), data.get('mapping'), data.get('key_column'), data.get('date_format'),
            data.get('digest')))

    @api.route(base + '/asset_types/<type_id>/import_batches', methods=['GET'])
    @pga_login_required
    def import_batches(type_id):
        return guarded(lambda: _registry(app).import_batches(type_id))

    @api.route(base + '/import_batches/<batch_id>/undo', methods=['POST'])
    @pga_login_required
    def undo_import(batch_id):
        return guarded(lambda: _registry(app).undo_import(user_id(), batch_id))

    # -- incidents (PM-INC): the person's own, started by hand or from an acknowledged alert -----------------------
    @api.route(base + '/incidents', methods=['GET'])
    @pga_login_required
    def list_incidents():
        return guarded(lambda: {'items': _incidents(app).list(user_id(), state=request.args.get('state'), days=number('days', None)), 'states': ['acknowledged', 'investigating', 'mitigated', 'resolved']})

    @api.route(base + '/incidents', methods=['POST'])
    @pga_login_required
    def start_incident():
        data = body()
        return guarded(lambda: _incidents(app).start(user_id(), data.get('title'), severity=data.get('severity') or 'medium', started_at=data.get('started_at'), alert=data.get('alert'),
                                                     server_id=data.get('server_id'), asset=data.get('asset'), project=data.get('project')))

    @api.route(base + '/incidents/<incident_id>', methods=['GET'])
    @pga_login_required
    def get_incident(incident_id):
        def work():
            found = _incidents(app).get(user_id(), incident_id)
            found['runbooks'] = _runbooks(app).for_incident(user_id(), found)
            found['follow_ups'] = _work_items(app).list(user_id(), link_kind='incident', link_id=found['id'])
            return found
        return guarded(work)

    @api.route(base + '/incidents/from-alert', methods=['POST'])
    @pga_login_required
    def incident_from_alert():
        """An acknowledged alert starts an incident (PM-D8); an open one for the same alert is returned instead of a second."""
        data = body()
        return guarded(lambda: _incidents(app).from_alert(user_id(), data.get('alert'), data.get('title'), severity=data.get('severity') or 'medium', server_id=data.get('server_id'),
                                                           asset=data.get('asset') or ''))

    @api.route(base + '/incidents/<incident_id>/start', methods=['POST'])
    @pga_login_required
    def move_incident_start(incident_id):
        return guarded(lambda: _incidents(app).move_start(user_id(), incident_id, body().get('started_at')))

    @api.route(base + '/incidents/<incident_id>/report', methods=['POST'])
    @pga_login_required
    def draft_incident_report(incident_id):
        """Make the draft incident report for this incident (PM-REP): Reporting's Incident report template, filled from the record and left as a draft for the person to edit."""
        def work():
            maker = getattr(app, '_cdeadmin_incident_report', None)
            if maker is None:
                raise WorkStoreError('Reporting is not available in this application.')
            found = _incidents(app).get(user_id(), incident_id)
            try:
                return maker(user_id(), found)
            except Exception as error:  # noqa: BLE001 - Reporting's refusals (rights, a missing template) are answered as they are said
                if type(error).__name__ == 'ReportStoreForbidden':
                    forbidden.append(str(error))
                    return None
                if type(error).__name__.startswith('ReportStore') or type(error).__name__ == 'TemplateError':
                    raise WorkStoreError(str(error)) from None
                raise
        forbidden: list[str] = []
        answer = guarded(work)
        if forbidden:
            return jsonify(success=0, errormsg=forbidden[0], code='forbidden'), 403
        return answer

    @api.route(base + '/incidents/<incident_id>/follow-ups', methods=['POST'])
    @pga_login_required
    def add_follow_up(incident_id):
        data = body()
        return guarded(lambda: _work_items(app).follow_up(user_id(), incident_id, data.get('title'), assignee=data.get('assignee') or '', due_on=data.get('due_on'),
                                                          description=data.get('description') or ''))

    # -- work items (PM-WI-01, 02) and follow-ups (PM-SUP-04) ----------------------------------------------------
    @api.route(base + '/items', methods=['GET'])
    @pga_login_required
    def list_work_items():
        return guarded(lambda: {'items': _work_items(app).list(user_id(), status=request.args.get('status'), link_kind=request.args.get('link_kind'), link_id=request.args.get('link_id')),
                                'attention': _work_items(app).attention(user_id())})

    @api.route(base + '/items', methods=['POST'])
    @pga_login_required
    def create_work_item():
        data = body()
        return guarded(lambda: _work_items(app).create(user_id(), data.get('title'), kind=data.get('kind') or 'task', description=data.get('description') or '', assignee=data.get('assignee') or '',
                                                       due_on=data.get('due_on'), labels=data.get('labels') or '', link_kind=data.get('link_kind') or '', link_id=data.get('link_id') or ''))

    @api.route(base + '/items/<item_id>', methods=['PUT'])
    @pga_login_required
    def update_work_item(item_id):
        data = body()
        return guarded(lambda: _work_items(app).update(user_id(), item_id, version=data.get('version'), title=data.get('title'), description=data.get('description'), status=data.get('status'),
                                                       assignee=data.get('assignee'), due_on=data.get('due_on'), labels=data.get('labels')))

    @api.route(base + '/items/<item_id>', methods=['DELETE'])
    @pga_login_required
    def delete_work_item(item_id):
        return guarded(lambda: _work_items(app).delete(user_id(), item_id, version=number('version', -1)))

    # -- the people directory: people, teams and the management tree (PM-D17) ---------------------------------------
    @api.route(base + '/people', methods=['GET'])
    @pga_login_required
    def list_people():
        return guarded(lambda: {'items': _people(app).list_people(query=request.args.get('query', ''), status=request.args.get('status'), team_id=request.args.get('team'),
                                                                  kind=request.args.get('kind'), limit=number('limit', 500))})

    @api.route(base + '/people', methods=['POST'])
    @pga_login_required
    @gate('pm.people.edit')
    def add_person():
        d = body()
        return guarded(lambda: _people(app).add_person(d.get('display_name'), email=d.get('email') or '', title=d.get('title') or '', phone=d.get('phone') or '', kind=d.get('kind') or 'person',
                                                       robin_user_id=d.get('robin_user_id'), manager_id=d.get('manager_id'), capacity_hours=d.get('capacity_hours'),
                                                       timezone_name=d.get('timezone') or ''))

    @api.route(base + '/people/<person_id>', methods=['GET'])
    @pga_login_required
    def get_person(person_id):
        return guarded(lambda: _people(app).get_person(person_id))

    @api.route(base + '/people/<person_id>', methods=['PUT'])
    @pga_login_required
    @gate('pm.people.edit')
    def update_person(person_id):
        d = body()
        extra = {'robin_user_id': d['robin_user_id']} if 'robin_user_id' in d else {}
        return guarded(lambda: _people(app).update_person(person_id, version=d.get('version'), display_name=d.get('display_name'), email=d.get('email'), title=d.get('title'), phone=d.get('phone'),
                                                          kind=d.get('kind'), status=d.get('status'), capacity_hours=d.get('capacity_hours'), timezone_name=d.get('timezone'), **extra))

    @api.route(base + '/people/<person_id>/manager', methods=['PUT'])
    @pga_login_required
    @gate('pm.people.edit')
    def set_manager(person_id):
        d = body()
        return guarded(lambda: _people(app).set_manager(person_id, d.get('manager_id'), version=d.get('version')))

    @api.route(base + '/people/tree', methods=['GET'])
    @pga_login_required
    def management_tree():
        return guarded(lambda: {'tree': _people(app).tree(request.args.get('root'), include_inactive=flag('include_inactive'))})

    @api.route(base + '/people/resources', methods=['GET'])
    @pga_login_required
    def people_resources():
        return guarded(lambda: {'items': _people(app).resources(team_id=request.args.get('team'))})

    @api.route(base + '/teams', methods=['GET'])
    @pga_login_required
    def list_teams():
        return guarded(lambda: {'items': _people(app).list_teams(), 'tree': _people(app).team_tree()})

    @api.route(base + '/teams', methods=['POST'])
    @pga_login_required
    @gate('pm.people.edit')
    def add_team():
        d = body()
        return guarded(lambda: _people(app).add_team(d.get('name'), kind=d.get('kind') or 'team', description=d.get('description') or '', parent_id=d.get('parent_id'), lead_id=d.get('lead_id')))

    @api.route(base + '/teams/<team_id>', methods=['GET'])
    @pga_login_required
    def get_team(team_id):
        return guarded(lambda: _people(app).get_team(team_id))

    @api.route(base + '/teams/<team_id>', methods=['PUT'])
    @pga_login_required
    @gate('pm.people.edit')
    def update_team(team_id):
        d = body()
        extra = {k: d[k] for k in ('parent_id', 'lead_id') if k in d}
        return guarded(lambda: _people(app).update_team(team_id, version=d.get('version'), name=d.get('name'), description=d.get('description'), kind=d.get('kind'), **extra))

    @api.route(base + '/teams/<team_id>', methods=['DELETE'])
    @pga_login_required
    @gate('pm.people.edit')
    def delete_team(team_id):
        return guarded(lambda: _people(app).delete_team(team_id, version=number('version', -1)))

    @api.route(base + '/teams/<team_id>/members', methods=['POST'])
    @pga_login_required
    @gate('pm.people.edit')
    def add_member(team_id):
        d = body()
        return guarded(lambda: _people(app).add_member(team_id, d.get('person_id'), d.get('role') or 'member'))

    @api.route(base + '/teams/<team_id>/members/<person_id>', methods=['DELETE'])
    @pga_login_required
    @gate('pm.people.edit')
    def remove_member(team_id, person_id):
        return guarded(lambda: _people(app).remove_member(team_id, person_id))

    @api.route(base + '/people/sources', methods=['GET'])
    @pga_login_required
    def list_people_sources():
        return guarded(lambda: {'items': _people(app).sources()})

    @api.route(base + '/people/sources', methods=['POST'])
    @pga_login_required
    @gate('pm.people.edit')
    def add_people_source():
        d = body()
        return guarded(lambda: _people(app).add_source(d.get('name'), d.get('kind'), connection_ref=d.get('connection_ref') or '', object_name=d.get('object_name') or '',
                                                       mapping=d.get('mapping') or {}, full_sync=bool(d.get('full_sync'))))

    # -- sharing and capabilities (access.py) ------------------------------------------------------------------------
    @api.route(base + '/access/me', methods=['GET'])
    @pga_login_required
    def access_me():
        from .access import CAPABILITIES
        return guarded(lambda: {'capabilities': {name: holds(current_user, name) for name in CAPABILITIES}, 'labels': CAPABILITIES, 'teams': sorted(_access(app).team_ids(user_id())),
                                'shared_with_me': _access(app).shared_with(user_id())})

    @api.route(base + '/access/grants', methods=['GET'])
    @pga_login_required
    def access_grants():
        kind, rid = request.args.get('kind', ''), request.args.get('id', '*')

        def work():
            access = _access(app)
            return {'items': access.grants_on(user_id(), kind, rid, access.owner_of(user_id(), kind, rid))}
        return guarded(work)

    @api.route(base + '/access/grants', methods=['POST'])
    @pga_login_required
    def access_share():
        data = body()

        def work():
            access = _access(app)
            kind, rid = data.get('kind'), data.get('id') or '*'
            done = access.share(user_id(), access.owner_of(user_id(), kind, rid), kind, rid, data.get('principal_kind'), data.get('principal_id'), data.get('level'), actor_user=current_user)
            return {'grant': done, 'items': access.grants_on(user_id(), kind, rid, done['owner_id'])}
        return guarded(work)

    @api.route(base + '/access/grants/<grant_id>', methods=['DELETE'])
    @pga_login_required
    def access_revoke(grant_id):
        return guarded(lambda: _access(app).revoke(user_id(), grant_id))

    # -- the scheduler (scheduler.py) --------------------------------------------------------------------------------
    @api.route(base + '/schedules', methods=['GET'])
    @pga_login_required
    def list_schedules():
        return guarded(lambda: {'running': bool(app.config.get('CDEADMIN_WORK_SCHEDULER')), 'items': _schedules(app).list(user_id()), 'jobs': list(__import__('pgadmin.cdeadmin.work_store.scheduler', fromlist=['JOBS']).JOBS)})

    @api.route(base + '/schedules', methods=['POST'])
    @pga_login_required
    def add_schedule():
        data = body()
        return guarded(lambda: _schedules(app).add(user_id(), data.get('job'), data.get('every_minutes'), target=data.get('target', '')))

    @api.route(base + '/schedules/<schedule_id>', methods=['PUT'])
    @pga_login_required
    def update_schedule(schedule_id):
        data = body()
        return guarded(lambda: _schedules(app).update(user_id(), schedule_id, every_minutes=data.get('every_minutes'), enabled=data.get('enabled')))

    @api.route(base + '/schedules/<schedule_id>', methods=['DELETE'])
    @pga_login_required
    def remove_schedule(schedule_id):
        return guarded(lambda: _schedules(app).remove(user_id(), schedule_id))

    @api.route(base + '/schedules/<schedule_id>/run', methods=['POST'])
    @pga_login_required
    def run_schedule(schedule_id):
        return guarded(lambda: _schedules(app).run_now(user_id(), schedule_id))

    # -- database assets and their state (asset_state.py) -------------------------------------------------------------
    @api.route(base + '/asset-state', methods=['GET'])
    @pga_login_required
    def asset_states():
        ids = [i for i in request.args.get('ids', '').split(',') if i]
        return guarded(lambda: {'items': _asset_states(app).states(user_id(), ids or None)})

    @api.route(base + '/asset-state/connections', methods=['GET'])
    @pga_login_required
    def asset_state_connections():
        return guarded(lambda: {'items': _asset_states(app).connections(user_id())})

    @api.route(base + '/asset-state/start', methods=['POST'])
    @pga_login_required
    def asset_state_start():
        return guarded(lambda: {'items': _asset_states(app).start_many(user_id(), body().get('asset_ids'))})

    @api.route(base + '/assets/<asset_id>/state', methods=['GET'])
    @pga_login_required
    def asset_state(asset_id):
        return guarded(lambda: _asset_states(app).state(user_id(), asset_id))

    @api.route(base + '/assets/<asset_id>/connection', methods=['PUT'])
    @pga_login_required
    def asset_link(asset_id):
        return guarded(lambda: _asset_states(app).link(user_id(), asset_id, body().get('connection_id')))

    @api.route(base + '/assets/<asset_id>/connection', methods=['DELETE'])
    @pga_login_required
    def asset_unlink(asset_id):
        return guarded(lambda: _asset_states(app).unlink(user_id(), asset_id))

    @api.route(base + '/assets/<asset_id>/check', methods=['POST'])
    @pga_login_required
    def asset_check(asset_id):
        return guarded(lambda: _asset_states(app).check(user_id(), asset_id))

    @api.route(base + '/people/sources/<source_id>', methods=['DELETE'])
    @pga_login_required
    @gate('pm.people.edit')
    def remove_people_source(source_id):
        return guarded(lambda: _people(app).remove_source(source_id))

    @api.route(base + '/people/sources/<source_id>/plan', methods=['POST'])
    @pga_login_required
    def plan_people_source(source_id):
        d = body()
        return guarded(lambda: _people(app).plan(source_id, d.get('rows') or [], full_sync=d.get('full_sync')))

    @api.route(base + '/people/sources/<source_id>/apply', methods=['POST'])
    @pga_login_required
    @gate('pm.people.edit')
    def apply_people_source(source_id):
        d = body()
        return guarded(lambda: _people(app).apply(source_id, _people(app).plan(source_id, d.get('rows') or [], full_sync=d.get('full_sync'))))

    @api.route(base + '/people/sources/<source_id>/sync', methods=['POST'])
    @pga_login_required
    @gate('pm.people.edit')
    def sync_people_source(source_id):
        """Read a database source through the person's own open connection, plan it and (with ``apply``) apply it. The plan is made again on the host from the rows read."""
        d = body()

        def work():
            people = _people(app)
            rows = read_people_source(app, user_id(), people.source(source_id))
            plan = people.plan(source_id, rows, full_sync=d.get('full_sync'))
            return {'plan': plan, 'applied': people.apply(source_id, plan) if d.get('apply') else None}
        return guarded(work)

    # -- runbooks on alerts, connections and assets (PM-SUP-01) -----------------------------------------------
    @api.route(base + '/runbooks', methods=['GET'])
    @pga_login_required
    def list_runbooks():
        return guarded(lambda: {'items': _runbooks(app).list(user_id())})

    @api.route(base + '/runbooks', methods=['POST'])
    @pga_login_required
    def link_runbook():
        data = body()
        return guarded(lambda: _runbooks(app).link(user_id(), data.get('target_kind'), data.get('target'), data.get('project_id'), data.get('asset_id'), data.get('title'), default=bool(data.get('default'))))

    @api.route(base + '/runbooks/<link_id>', methods=['DELETE'])
    @pga_login_required
    def unlink_runbook(link_id):
        return guarded(lambda: _runbooks(app).unlink(user_id(), link_id))

    # -- tracker links: read-only references with a cached snapshot (trackers.py) -----------------------------------------
    @api.route(base + '/trackers', methods=['GET'])
    @pga_login_required
    def list_tracker_links():
        a = request.args
        from .trackers import PROVIDERS
        return guarded(lambda: {'items': _trackers(app).list(user_id(), link_kind=a.get('link_kind') or None, link_id=a.get('link_id') or None),
                                'providers': [{'id': k, 'label': v['label']} for k, v in PROVIDERS.items()]})

    @api.route(base + '/trackers', methods=['POST'])
    @pga_login_required
    def add_tracker_link():
        d = body()
        return guarded(lambda: _trackers(app).link(user_id(), d.get('url'), link_kind=d.get('link_kind', ''), link_id=d.get('link_id', '')))

    @api.route(base + '/trackers/refresh', methods=['POST'])
    @pga_login_required
    def refresh_tracker_links():
        return guarded(lambda: _trackers(app).refresh_all(user_id()))

    @api.route(base + '/trackers/<link_id>/refresh', methods=['POST'])
    @pga_login_required
    def refresh_tracker_link(link_id):
        return guarded(lambda: _trackers(app).refresh(user_id(), link_id))

    @api.route(base + '/trackers/<link_id>', methods=['DELETE'])
    @pga_login_required
    def unlink_tracker(link_id):
        return guarded(lambda: _trackers(app).unlink(user_id(), link_id))

    # -- runbook authoring (runbook_docs.py) ---------------------------------------------------------------------------
    @api.route(base + '/runbook-docs', methods=['GET'])
    @pga_login_required
    def list_runbook_docs():
        return guarded(lambda: {'items': _runbook_docs(app).list(user_id(), status=request.args.get('status') or None)})

    @api.route(base + '/runbook-docs', methods=['POST'])
    @pga_login_required
    def create_runbook_doc():
        d = body()
        return guarded(lambda: _runbook_docs(app).create(user_id(), d.get('title'), d.get('summary', ''), d.get('steps')))

    @api.route(base + '/runbook-docs/<doc_id>', methods=['GET'])
    @pga_login_required
    def get_runbook_doc(doc_id):
        return guarded(lambda: _runbook_docs(app).get(user_id(), doc_id))

    @api.route(base + '/runbook-docs/<doc_id>', methods=['PUT'])
    @pga_login_required
    def save_runbook_doc(doc_id):
        d = body()
        return guarded(lambda: _runbook_docs(app).save(user_id(), doc_id, version=d.get('version'), title=d.get('title'), summary=d.get('summary'), steps=d.get('steps'), status=d.get('status')))

    @api.route(base + '/runbook-docs/<doc_id>', methods=['DELETE'])
    @pga_login_required
    def delete_runbook_doc(doc_id):
        return guarded(lambda: _runbook_docs(app).delete(user_id(), doc_id, version=number('version', None)))

    @api.route(base + '/runbook-docs/<doc_id>/link', methods=['POST'])
    @pga_login_required
    def link_runbook_doc(doc_id):
        d = body()
        return guarded(lambda: _runbook_docs(app).link(user_id(), doc_id, d.get('target_kind'), d.get('target'), default=bool(d.get('default'))))

    @api.route(base + '/runbook-docs/<doc_id>/markdown', methods=['GET'])
    @pga_login_required
    def runbook_doc_markdown(doc_id):
        return guarded(lambda: {'markdown': _runbook_docs(app).markdown(user_id(), doc_id)})

    # -- system checks (system_checks.py) -----------------------------------------------------------------------------
    @api.route(base + '/systems/version-currency', methods=['GET'])
    @pga_login_required
    def version_currency():
        from .system_checks import SystemChecks
        return guarded(lambda: SystemChecks(_registry(app)).version_currency())

    @api.route(base + '/systems/version-currency/remind', methods=['POST'])
    @pga_login_required
    def version_currency_remind():
        from .system_checks import SystemChecks
        return guarded(lambda: SystemChecks(_registry(app)).post_reminders(_feed(app), user_id()))

    # -- planning: tasks, milestones, releases and windows, the calendar and the DDN views (planning.py, plan_ddn.py) -----
    @api.route(base + '/plan', methods=['GET'])
    @pga_login_required
    def list_plan():
        a = request.args
        return guarded(lambda: {'items': _planning(app).list(user_id(), kind=a.get('kind') or None, project=a.get('project') or None, since=a.get('from') or None, until=a.get('to') or None,
                                                             include_done=a.get('include_done', '1') != '0'),
                                'dependencies': _planning(app).dependencies(user_id())})

    @api.route(base + '/plan', methods=['POST'])
    @pga_login_required
    def add_plan_item():
        d = body()
        return guarded(lambda: _planning(app).add(user_id(), d.get('kind'), d.get('title'), d.get('starts_on'), d.get('ends_on'), label=d.get('label', ''), status=d.get('status', 'planned'),
                                                  project=d.get('project', ''), parent_id=d.get('parent_id', ''), progress=d.get('progress', 0), assignee=d.get('assignee', ''),
                                                  hours=d.get('hours', 0), notes=d.get('notes', '')))

    @api.route(base + '/plan/<item_id>', methods=['PUT'])
    @pga_login_required
    def update_plan_item(item_id):
        d = body()
        keys = ('title', 'label', 'starts_on', 'ends_on', 'status', 'project', 'parent_id', 'progress', 'assignee', 'hours', 'notes')
        return guarded(lambda: _planning(app).update(user_id(), item_id, version=d.get('version'), **{k: d[k] for k in keys if k in d}))

    @api.route(base + '/plan/<item_id>', methods=['DELETE'])
    @pga_login_required
    def delete_plan_item(item_id):
        return guarded(lambda: _planning(app).delete(user_id(), item_id, version=number('version', None)))

    @api.route(base + '/plan/dependencies', methods=['POST'])
    @pga_login_required
    def add_plan_dependency():
        d = body()
        return guarded(lambda: _planning(app).depend(user_id(), d.get('before_id'), d.get('after_id')))

    @api.route(base + '/plan/dependencies/<dependency_id>', methods=['DELETE'])
    @pga_login_required
    def remove_plan_dependency(dependency_id):
        return guarded(lambda: _planning(app).undepend(user_id(), dependency_id))

    @api.route(base + '/plan/calendar', methods=['GET'])
    @pga_login_required
    def plan_calendar():
        def work():
            uid = user_id()
            try:
                due = _registry(app).due_assets(within_days=400)
            except Exception:  # noqa: BLE001 - the calendar still shows what it can
                due = []
            return {'items': _planning(app).calendar(uid, request.args.get('from'), request.args.get('to'), work_items=_work_items(app).list(uid, status='open'), assets=due)}
        return guarded(work)

    @api.route(base + '/plan/ddn', methods=['GET'])
    @pga_login_required
    def plan_ddn():
        from . import plan_ddn as render

        def work():
            uid, a = user_id(), request.args
            view = a.get('view', 'gantt')
            if view not in render.VIEWS:
                raise WorkStoreError('A view is one of: %s.' % ', '.join(render.VIEWS))
            planning = _planning(app)
            items = planning.list(uid, project=a.get('project') or None, since=a.get('from') or None, until=a.get('to') or None, include_done=a.get('include_done', '1') != '0')
            try:
                if view == 'gantt':
                    text = render.gantt(items, planning.dependencies(uid), title=a.get('title') or 'Plan')
                elif view == 'roadmap':
                    text = render.roadmap(items, title=a.get('title') or 'Roadmap')
                elif view == 'calendar':
                    start, end = a.get('from'), a.get('to')
                    if not start or not end:
                        raise WorkStoreError('A calendar needs a first and a last day.')
                    text = render.calendar(planning.calendar(uid, start, end, work_items=_work_items(app).list(uid, status='open')), title=a.get('title') or 'Calendar')
                else:
                    caps = {p['display_name']: p['capacity_hours'] for p in _people(app).list_people(status='active')}
                    text = render.resources(items, caps, bucket=a.get('bucket', 'week'), title=a.get('title') or 'Workload')
            except ValueError as error:
                raise WorkStoreError(str(error)) from None
            return {'view': view, 'ddn': text, 'items': len(items)}
        return guarded(work)

    # -- rotations, overrides, swaps, tiers and escalation (rotations.py) -------------------------------------------
    @api.route(base + '/rotations', methods=['GET'])
    @pga_login_required
    def list_rotations():
        return guarded(lambda: {'items': _rotations(app).list(user_id()), 'tiers': _rotations(app).tiers_at(user_id(), None, (lambda n: {'person': n['person'], 'until': n['until']} if n['person'] else None)(_on_call(app).now(user_id())))})

    @api.route(base + '/rotations', methods=['POST'])
    @pga_login_required
    @gate('pm.oncall.edit')
    def add_rotation():
        d = body()
        return guarded(lambda: _rotations(app).add(user_id(), d.get('name'), d.get('people'), tier=d.get('tier', 1), shift_hours=d.get('shift_hours', 168), anchor_at=d.get('anchor_at')))

    @api.route(base + '/rotations/<rotation_id>', methods=['PUT'])
    @pga_login_required
    @gate('pm.oncall.edit')
    def update_rotation(rotation_id):
        d = body()
        return guarded(lambda: _rotations(app).update(user_id(), rotation_id, version=d.get('version'), people=d.get('people'), enabled=d.get('enabled'), shift_hours=d.get('shift_hours'),
                                                    tier=d.get('tier'), name=d.get('name')))

    @api.route(base + '/rotations/<rotation_id>', methods=['DELETE'])
    @pga_login_required
    @gate('pm.oncall.edit')
    def remove_rotation(rotation_id):
        return guarded(lambda: _rotations(app).remove(user_id(), rotation_id))

    @api.route(base + '/rotations/<rotation_id>/timeline', methods=['GET'])
    @pga_login_required
    def rotation_timeline(rotation_id):
        return guarded(lambda: {'items': _rotations(app).timeline(user_id(), rotation_id, request.args.get('from'), request.args.get('to')),
                                'overrides': _rotations(app).overrides(user_id(), rotation_id, request.args.get('from'))})

    @api.route(base + '/rotations/<rotation_id>/overrides', methods=['POST'])
    @pga_login_required
    @gate('pm.oncall.edit')
    def add_override(rotation_id):
        d = body()
        return guarded(lambda: _rotations(app).override(user_id(), rotation_id, d.get('person'), d.get('starts_at'), d.get('ends_at'), d.get('reason', '')))

    @api.route(base + '/rotations/<rotation_id>/swap', methods=['POST'])
    @pga_login_required
    @gate('pm.oncall.edit')
    def swap_shifts(rotation_id):
        d = body()
        return guarded(lambda: {'items': _rotations(app).swap(user_id(), rotation_id, d.get('at_a'), d.get('at_b'), d.get('reason', ''))})

    @api.route(base + '/overrides/<override_id>', methods=['DELETE'])
    @pga_login_required
    @gate('pm.oncall.edit')
    def remove_override(override_id):
        return guarded(lambda: _rotations(app).remove_override(user_id(), override_id))

    @api.route(base + '/escalation/policies', methods=['GET'])
    @pga_login_required
    def list_policies():
        return guarded(lambda: {'items': _escalations(app).policies(user_id())})

    @api.route(base + '/escalation/policies', methods=['POST'])
    @pga_login_required
    @gate('pm.oncall.edit')
    def add_policy():
        d = body()
        return guarded(lambda: _escalations(app).add_policy(user_id(), d.get('name'), d.get('steps'), default=bool(d.get('default'))))

    @api.route(base + '/escalation/policies/<policy_id>', methods=['DELETE'])
    @pga_login_required
    @gate('pm.oncall.edit')
    def remove_policy(policy_id):
        return guarded(lambda: _escalations(app).remove_policy(user_id(), policy_id))

    @api.route(base + '/incidents/<incident_id>/escalation', methods=['GET'])
    @pga_login_required
    def incident_escalation(incident_id):
        def work():
            incident = _incidents(app).get(user_id(), incident_id)
            return {'due': _escalations(app).due(user_id(), incident['started_at'], policy_id=request.args.get('policy')) if incident['state'] != 'resolved' else [],
                    'history': _escalations(app).history(incident_id)}
        return guarded(work)

    @api.route(base + '/incidents/<incident_id>/escalate', methods=['POST'])
    @pga_login_required
    def escalate_incident(incident_id):
        def work():
            incident = _incidents(app).get(user_id(), incident_id)
            if incident['state'] == 'resolved':
                raise WorkStoreError('A resolved incident is not escalated.')
            fresh = _escalations(app).escalate(user_id(), incident_id, incident['started_at'], policy_id=(body().get('policy') or None))
            return {'escalated': fresh, 'history': _escalations(app).history(incident_id)}
        return guarded(work)

    # -- on call (PM-SCH-02) and the handover log (PM-SUP-02) ---------------------------------------------------
    @api.route(base + '/on-call', methods=['GET'])
    @pga_login_required
    def on_call():
        return guarded(lambda: dict(_on_call(app).now(user_id()), shifts=_on_call(app).shifts(user_id(), since=_on_call(app).now(user_id())['as_of'])))

    @api.route(base + '/on-call/shifts', methods=['POST'])
    @pga_login_required
    @gate('pm.oncall.edit')
    def add_shift():
        data = body()
        return guarded(lambda: _on_call(app).add_shift(user_id(), data.get('person'), data.get('starts_at'), data.get('ends_at'), data.get('note') or ''))

    @api.route(base + '/on-call/shifts/<shift_id>', methods=['DELETE'])
    @pga_login_required
    @gate('pm.oncall.edit')
    def remove_shift(shift_id):
        return guarded(lambda: _on_call(app).remove_shift(user_id(), shift_id))

    @api.route(base + '/handover', methods=['GET'])
    @pga_login_required
    def handover():
        return guarded(lambda: _handover(app).for_incoming(user_id(), _incidents(app), _on_call(app)))

    @api.route(base + '/handover', methods=['POST'])
    @pga_login_required
    def write_handover():
        data = body()
        return guarded(lambda: _handover(app).write(user_id(), data.get('author'), data.get('happened') or '', data.get('still_open') or '', data.get('next_person') or ''))

    @api.route(base + '/incidents/<incident_id>/state', methods=['POST'])
    @pga_login_required
    def set_incident_state(incident_id):
        data = body()
        return guarded(lambda: _incidents(app).set_state(user_id(), incident_id, data.get('state'), version=data.get('version'), note=data.get('note')))

    @api.route(base + '/incidents/<incident_id>/notes', methods=['POST'])
    @pga_login_required
    def add_incident_note(incident_id):
        data = body()
        return guarded(lambda: _incidents(app).add_note(user_id(), incident_id, data.get('text'), link=bool(data.get('link'))))

    @api.route(base + '/incidents/<incident_id>/cause', methods=['POST'])
    @pga_login_required
    def set_incident_cause(incident_id):
        return guarded(lambda: _incidents(app).set_cause(user_id(), incident_id, body().get('cause', '')))

    app.register_blueprint(api)
