##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""The user dashboard's route: the signed-in user's tiles in one answer."""

from __future__ import annotations


def definitions_for_user(user_id):
    """The user's registered endpoints as connection definitions.

    Reads registrations and their verification state; opens nothing."""
    from pgadmin.cdeadmin.connection_state.runtime import describe_endpoint
    from pgadmin.model import EndpointProfile

    rows = []
    for endpoint in EndpointProfile.query.filter_by(user_id=user_id).all():
        try:
            item = describe_endpoint(endpoint)
        except Exception:  # noqa: BLE001 - one bad registration hides no other
            continue
        runtime = getattr(endpoint, 'runtime_identity', None)
        item['verification_state'] = getattr(
            runtime, 'verification_state', None) or 'unverified'
        rows.append(item)
    return rows


def init_app(app) -> None:
    """Register the blueprint (idempotent)."""
    from flask import Blueprint, jsonify
    from flask_security import current_user
    from pgadmin.user_login_check import pga_login_required

    if 'cdeadmin_user_dashboard' in app.blueprints:
        return
    api = Blueprint('cdeadmin_user_dashboard', __name__)

    @api.route('/cdeadmin/user_dashboard/summary', methods=['GET'])
    @pga_login_required
    def summary():
        from pgadmin.cdeadmin.connection_state.runtime import (
            apply_pending, service,
        )
        from .summary import build_summary

        user_id = int(current_user.id)
        states = service()
        try:
            states.sync(definitions_for_user(user_id))
            apply_pending()
        except Exception:  # noqa: BLE001 - the tile will say it is unavailable
            app.logger.exception('Connection definitions could not be read')
        user = {
            'name': getattr(current_user, 'username', None)
            or getattr(current_user, 'email', None) or '',
            'last_sign_in': getattr(current_user, 'last_login_at', None),
            'signed_in_at': getattr(current_user, 'current_login_at', None),
        }
        return jsonify(success=1, data=build_summary(
            user=user, user_id=user_id, connection_state=states))

    app.register_blueprint(api)
