##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""The signed-in user's own activity journal settings and the runs their page reports (docs/PROJECT_MANAGER.md PM-D12).

Nothing here reads or writes another person's journal: every route works on the signed-in user.
"""

from __future__ import annotations


def init_app(app) -> None:
    """Register the blueprint (idempotent)."""
    from flask import Blueprint, jsonify, request
    from flask_security import current_user
    from pgadmin.user_login_check import pga_login_required

    from .activity_journal import MAX_RETENTION_DAYS, JournalError, shared_journal

    if 'cdeadmin_activity_journal' in app.blueprints:
        return
    api = Blueprint('cdeadmin_activity_journal', __name__)
    base = '/cdeadmin/activity'

    def user_id():
        return int(current_user.id)

    def body():
        data = request.get_json(silent=True)
        return data if isinstance(data, dict) else {}

    @api.route(base + '/retention', methods=['GET'])
    @pga_login_required
    def get_retention():
        return jsonify(success=1, data={'days': shared_journal().retention_days(user_id()), 'maximum': MAX_RETENTION_DAYS})

    @api.route(base + '/retention', methods=['PUT'])
    @pga_login_required
    def put_retention():
        try:
            days = shared_journal().set_retention(user_id(), body().get('days'))
        except JournalError as error:
            return jsonify(success=0, errormsg=str(error)), 400
        return jsonify(success=1, data={'days': days, 'maximum': MAX_RETENTION_DAYS})

    @api.route(base + '/runs', methods=['POST'])
    @pga_login_required
    def report_run():
        """ETL and CDC run in the page, so the page says how a run ended; the host writes it to this user's journal only."""
        from pgadmin.cdeadmin.workspace import activity_hooks
        data = body()
        written = activity_hooks.reported_run(user_id(), data.get('kind'), data.get('run_id'), data.get('outcome'),
                                              duration_ms=data.get('duration_ms'))
        if not written:
            return jsonify(success=0, errormsg='A run is reported with a kind (etl or cdc), its id and an outcome '
                                               '(ok, failed, cancelled or info).'), 400
        return jsonify(success=1, data={'recorded': True})

    app.register_blueprint(api)
