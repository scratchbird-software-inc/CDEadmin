##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""The report template routes (docs/REPORTING.md RP-TPL, RP-D8), ``/cdeadmin/reports/...``, for signed-in users.

**Permissions (RP-D8).** Designing a template (create, change, copy, import, delete, move it between WIP, DRAFT and PENDING) needs
``report.template.edit``; approving it needs ``report.template.approve``; an Administrator holds both. Reading, previewing and exporting need only the
sign-in: a preview shows only data the person may already read. A preview writes, sends and logs nothing.
"""

from __future__ import annotations

EDIT, APPROVE = 'report.template.edit', 'report.template.approve'            # report.send and report.signoff are in report_routes.py


def _can(user, permission: str) -> bool:
    check = getattr(user, 'has_permission', None)
    try:
        return bool(check(permission)) if callable(check) else False
    except Exception:  # noqa: BLE001
        return False


def assets_provider(registry):
    """Rows of a Project Manager asset type for a table block: ``Name``, ``Status`` and each field by its label, as text."""
    from .preview import SourceUnavailable

    def provider(source):
        if source.get('kind') != 'assets':
            raise SourceUnavailable('this kind of source is not available to reports yet')
        wanted = str(source.get('asset_type') or '').casefold()
        found = next((t for t in registry.list_types() if t['name'].casefold() == wanted), None)
        if found is None:
            raise SourceUnavailable('there is no asset type named %s' % source.get('asset_type'))
        columns = ['Name', 'Status'] + [f['label'] for f in found['fields']]
        rows = []
        for asset in registry.list_assets(found['id'], limit=1000)['assets']:
            rows.append([asset['name'], str((asset.get('status') or {}).get('state') or '')]
                        + [('' if asset['values'].get(f['key']) is None else str(asset['values'][f['key']])) for f in found['fields']])
        return columns, rows
    return provider


def init_app(app) -> None:
    """Register the blueprint (idempotent)."""
    from flask import Blueprint, Response, jsonify, request
    from flask_security import current_user
    from pgadmin.user_login_check import pga_login_required

    from ..report_engine import write_html, write_markdown
    from . import model
    from .preview import TemplateError, build_document
    from .store import ReportStoreConflict, ReportStoreError, ReportStoreForbidden, ReportStoreNotFound, ReportTemplates

    if 'cdeadmin_report_templates' in app.blueprints:
        return
    api = Blueprint('cdeadmin_report_templates', __name__)
    base = '/cdeadmin/reports'

    def store() -> ReportTemplates:
        found = getattr(app, '_cdeadmin_report_templates', None)
        if found is None:
            found = app._cdeadmin_report_templates = ReportTemplates()
        return found

    def user_id() -> int:
        return int(current_user.id)

    def body() -> dict:
        data = request.get_json(silent=True)
        return data if isinstance(data, dict) else {}

    def need(permission: str) -> None:
        if not _can(current_user, permission):
            raise ReportStoreForbidden('You do not have the permission this needs (%s).' % permission)

    def guarded(work):
        try:
            return jsonify(success=1, data=work())
        except TemplateError as error:
            return jsonify(success=0, errormsg=str(error), path=error.path, code='template_invalid'), 400
        except ReportStoreNotFound as error:
            return jsonify(success=0, errormsg=str(error), code=error.code), 404
        except ReportStoreConflict as error:
            return jsonify(success=0, errormsg=str(error), code=error.code), 409
        except ReportStoreForbidden as error:
            return jsonify(success=0, errormsg=str(error), code=error.code), 403
        except ReportStoreError as error:
            return jsonify(success=0, errormsg=str(error), code=error.code), 400

    def revision(data=None) -> int:
        raw = (data or {}).get('expected_revision', request.args.get('expected_revision'))
        try:
            return int(raw)
        except (TypeError, ValueError):
            raise ReportStoreError('Say which revision you read (expected_revision).') from None

    def registry():
        from pgadmin.cdeadmin.work_store.routes import _registry
        return _registry(app)

    @api.route(base + '/templates', methods=['GET'])
    @pga_login_required
    def list_templates():
        return guarded(lambda: {'items': store().list(), 'can_edit': _can(current_user, EDIT), 'can_approve': _can(current_user, APPROVE),
                                'you': user_id()})

    @api.route(base + '/templates', methods=['POST'])
    @pga_login_required
    def create_template():
        def work():
            need(EDIT)
            data = body()
            return store().create(user_id(), data.get('name'), data.get('template'))
        return guarded(work)

    @api.route(base + '/templates/import', methods=['POST'])
    @pga_login_required
    def import_template():
        def work():
            need(EDIT)
            data = body()
            return store().import_text(user_id(), data.get('text'), data.get('name'))
        return guarded(work)

    @api.route(base + '/catalog', methods=['GET'])
    @pga_login_required
    def catalog():
        """What the designer offers: block types, field kinds, operators, classifications, and the Project Manager asset types a table can read."""
        def work():
            types = [{'name': t['name'], 'fields': [f['label'] for f in t['fields']]} for t in registry().list_types()]
            return {'block_types': list(model.BLOCK_TYPES), 'parameter_types': list(model.PARAM_TYPES), 'operators': list(model.OPERATORS),
                    'classifications': list(model.CLASSIFICATIONS), 'formats': list(model.FORMATS), 'meta_fields': list(model.META_FIELDS),
                    'footer_fields': list(model.FOOTER_FIELDS), 'asset_types': types,
                    'limits': {'blocks': model.MAX_BLOCKS, 'parameters': model.MAX_PARAMETERS, 'sample_rows': model.MAX_SAMPLE_ROWS}}
        return guarded(work)

    @api.route(base + '/templates/preview', methods=['POST'])
    @pga_login_required
    def preview():
        def work():
            data = body()
            content = data.get('template')
            if not isinstance(content, dict):
                raise TemplateError('Send the template to preview.', 'template')
            mode = data.get('mode', 'sample')
            document, found = build_document(content, data.get('parameters'), assets_provider(registry()), mode=mode,
                                             author=getattr(current_user, 'username', None), version=data.get('version'))
            include = bool(data.get('include_sensitive'))
            return {'html': write_html(document, include_sensitive=include), 'markdown': write_markdown(document, include_sensitive=include).text, 'found': found,
                    'sensitive': model.sensitive_blocks(model.normalize(content)), 'needed_prompts': model.needed_prompts(model.normalize(content))}
        return guarded(work)

    @api.route(base + '/templates/import-workbook', methods=['POST'])
    @pga_login_required
    def import_workbook():
        """Read a sheet of an XLSX or ODS the person chose (base64 in ``workbook``) as an imported data set. Nothing is stored here: the designer puts the answer in the template,
        which the person then saves. The file is not kept."""
        def work():
            import base64
            import binascii
            from .workbook_import import WorkbookRefused, import_sheet
            need(EDIT)
            data = body()
            try:
                raw = base64.b64decode(data.get('workbook') or '', validate=True)
                return import_sheet(raw, data.get('filename'), data.get('sheet') or None, taken=data.get('taken') or ())
            except binascii.Error:
                raise ReportStoreError('The file could not be read.') from None
            except WorkbookRefused as error:
                raise ReportStoreError(str(error)) from None
        return guarded(work)

    @api.route(base + '/templates/<template_id>', methods=['GET'])
    @pga_login_required
    def get_template(template_id):
        return guarded(lambda: dict(store().get(template_id), can_edit=_can(current_user, EDIT), can_approve=_can(current_user, APPROVE)))

    @api.route(base + '/templates/<template_id>', methods=['PUT'])
    @pga_login_required
    def update_template(template_id):
        def work():
            need(EDIT)
            data = body()
            return store().update(user_id(), template_id, data.get('template'), revision(data))
        return guarded(work)

    @api.route(base + '/templates/<template_id>', methods=['DELETE'])
    @pga_login_required
    def delete_template(template_id):
        def work():
            need(EDIT)
            return store().delete(user_id(), template_id, revision())
        return guarded(work)

    @api.route(base + '/templates/<template_id>/status', methods=['POST'])
    @pga_login_required
    def template_status(template_id):
        def work():
            data = body()
            to = data.get('to')
            if to == 'APPROVED':
                need(APPROVE)
            else:
                need(EDIT)
            return store().set_status(user_id(), template_id, to, revision(data), can_approve=_can(current_user, APPROVE))
        return guarded(work)

    @api.route(base + '/templates/<template_id>/duplicate', methods=['POST'])
    @pga_login_required
    def duplicate_template(template_id):
        def work():
            need(EDIT)
            return store().duplicate(user_id(), template_id, body().get('name'))
        return guarded(work)

    @api.route(base + '/templates/<template_id>/events', methods=['GET'])
    @pga_login_required
    def template_events(template_id):
        return guarded(lambda: {'items': store().events(template_id)})

    @api.route(base + '/templates/<template_id>/versions/<int:version>', methods=['GET'])
    @pga_login_required
    def template_version(template_id, version):
        return guarded(lambda: store().get_version(template_id, version))

    @api.route(base + '/templates/<template_id>/export', methods=['GET'])
    @pga_login_required
    def export_template(template_id):
        try:
            raw = request.args.get('version')
            name, text = store().export(template_id, int(raw) if raw else None)
        except ReportStoreNotFound as error:
            return jsonify(success=0, errormsg=str(error), code=error.code), 404
        except ValueError:
            return jsonify(success=0, errormsg='The version is a whole number.'), 400
        return Response(text, mimetype='application/json; charset=utf-8', headers={
            'Content-Disposition': 'attachment; filename="%s"' % name, 'Cache-Control': 'no-store'})

    from .report_routes import add_routes
    add_routes(app, api, {'store': store, 'user_id': user_id, 'body': body, 'need': need, 'guarded': guarded, 'revision': revision, 'registry': registry,
                          'can': _can, 'login': pga_login_required})
    app.register_blueprint(api)
