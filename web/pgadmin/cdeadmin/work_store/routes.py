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
        found = app._cdeadmin_incidents = Incidents(on_resolved=lambda incident: getattr(app, '_cdeadmin_incident_resolved', lambda _i: [])(incident))
    return found


def init_app(app) -> None:
    """Register the blueprint (idempotent)."""
    from flask import Blueprint, Response, jsonify, request
    from flask_security import current_user
    from pgadmin.user_login_check import pga_login_required

    from .store import WorkStoreConflict, WorkStoreError, WorkStoreNotFound

    if 'cdeadmin_work_assets' in app.blueprints:
        return
    api = Blueprint('cdeadmin_work_assets', __name__)
    base = '/cdeadmin/work'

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
        except WorkStoreError as error:
            return jsonify(success=0, errormsg=str(error), code=error.code), 400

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
    def create_type():
        data = body()
        return guarded(lambda: _registry(app).create_type(data.get('name'), data.get('fields'), data.get('description', '')))

    @api.route(base + '/asset_types/<type_id>', methods=['GET'])
    @pga_login_required
    def get_type(type_id):
        return guarded(lambda: _registry(app).get_type(type_id))

    @api.route(base + '/asset_types/<type_id>', methods=['PUT'])
    @pga_login_required
    def update_type(type_id):
        data = body()
        return guarded(lambda: _registry(app).update_type(
            type_id, name=data.get('name'), description=data.get('description'), fields=data.get('fields'),
            expected_version=data.get('expected_version')))

    @api.route(base + '/asset_types/<type_id>', methods=['DELETE'])
    @pga_login_required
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
        return guarded(lambda: _incidents(app).get(user_id(), incident_id))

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
