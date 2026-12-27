##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""The Health Reporter status routes (docs/HEALTH_REPORTER.md 5.6), ``/cdeadmin/health/...``, for signed-in users.

The status routes are read-only: the Status surface shows what the engine has kept in ``health.fdb`` and runs nothing. Importing and exporting a
configuration (HR-NAG-IMP-01, IMP-03) need ``hr.config.import`` (docs/PERMISSION_REGISTER.md, key proposed, not yet approved by the owner); an
administrator holds it. An import never switches on command execution, which stays off until an administrator enables it (HR-D9). Running the
checks is still the command-line command.
"""

from __future__ import annotations

import io
import os
import time
import zipfile

from . import export, model, nagios_resolve, status_views
from .commands import read_configuration
from .store import HealthStore

IMPORT = 'hr.config.import'
MAX_FINDINGS = 500


def load(store):
    """``(configuration, saved states, resolved objects)`` as the store holds them now."""
    definitions, main = store.configuration()
    resolved = nagios_resolve.resolve(definitions)
    options = {name: value for name, value, _line in (main.options if main else [])}
    config = model.build(resolved, options)
    config.commands = {name: (line, place) for name, (line, place) in config.commands.items()}
    return config, store.states(), resolved, bool(definitions)


def init_app(app) -> None:
    from flask import Blueprint, Response, jsonify, request
    from flask_security import current_user
    from pgadmin.user_login_check import pga_login_required

    if 'cdeadmin_health' in app.blueprints:
        return
    api = Blueprint('cdeadmin_health', __name__)
    base = '/cdeadmin/health'

    def with_store(work):
        store = HealthStore()
        try:
            return work(store)
        finally:
            store.close()

    @api.route(base + '/status', methods=['GET'])
    @pga_login_required
    def status():
        def work(store):
            config, saved, resolved, has_config = load(store)
            answer = status_views.build(config, saved, resolved)
            answer['configured'] = has_config
            return answer
        return jsonify(success=1, data=with_store(work))

    @api.route(base + '/detail/<path:key>', methods=['GET'])
    @pga_login_required
    def detail(key):
        def work(store):
            config, saved, _resolved, _has = load(store)
            return status_views.detail(config, saved, store, key)
        found = with_store(work)
        if found is None:
            return jsonify(success=0, errormsg='There is no host or service %s.' % key, code='not_found'), 404
        return jsonify(success=1, data=found)

    def allowed():
        check = getattr(current_user, 'has_permission', None)
        try:
            return bool(check(IMPORT)) if callable(check) else False
        except Exception:  # noqa: BLE001
            return False

    def refuse():
        return jsonify(success=0, errormsg='You do not have the permission this needs (%s).' % IMPORT, code='forbidden'), 403

    @api.route(base + '/import', methods=['POST'])
    @pga_login_required
    def import_configuration():
        """Read a Nagios main configuration from a path on this machine. ``apply`` false (the default) is a preview and keeps nothing."""
        if not allowed():
            return refuse()
        data = request.get_json(silent=True) or {}
        path = str(data.get('path') or '').strip()
        apply = data.get('apply') is True
        if not path or not os.path.isfile(path):
            return jsonify(success=0, errormsg='There is no file at that path on this machine.', code='no_file'), 400
        store = HealthStore() if apply else None
        try:
            findings, counts = read_configuration(path, store, str(getattr(current_user, 'username', None) or getattr(current_user, 'email', '') or 'user'), time.time())
        except OSError as error:
            return jsonify(success=0, errormsg='The file could not be read: %s' % error.strerror, code='unreadable'), 400
        finally:
            if store is not None:
                store.close()
        shown = [{'severity': f.severity, 'code': f.code, 'message': f.message, 'file': f.file, 'line': f.line, 'object': f.object} for f in findings[:MAX_FINDINGS]]
        return jsonify(success=1, data={'applied': apply, 'counts': counts, 'findings': shown, 'finding_total': len(findings),
                                        'errors': sum(1 for f in findings if f.severity == 'error'), 'warnings': sum(1 for f in findings if f.severity == 'warning')})

    @api.route(base + '/export', methods=['GET'])
    @pga_login_required
    def export_configuration():
        """The kept configuration as Nagios files in one zip. Resource macro values are never held, so never written (HR-NAG-IMP-02)."""
        if not allowed():
            return refuse()
        store = HealthStore()
        try:
            definitions, main = store.configuration()
        finally:
            store.close()
        if not definitions:
            return jsonify(success=0, errormsg='Nothing has been imported, so there is nothing to export.', code='empty'), 404
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, 'w', zipfile.ZIP_DEFLATED) as archive:
            for name, text in export.export_files(definitions, main).items():
                archive.writestr(name, text)
        return Response(buffer.getvalue(), mimetype='application/zip', headers={'Content-Disposition': 'attachment; filename="nagios-configuration.zip"'})

    app.register_blueprint(api)
