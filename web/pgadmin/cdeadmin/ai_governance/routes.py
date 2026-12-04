##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################


"""The AI authorization route (docs/AI_HOST_AUTHORITY_DESIGN.md section 3)."""

from __future__ import annotations

from .authorization import AIAuthorization
from .common import GovernanceError
from .profiles import ProfileNotFound, ProjectProfileSource, load_context

EXTENSION_KEY = 'cdeadmin_ai_authorization'


def authorization_for(app) -> AIAuthorization:
    """The one authorization authority of the process (it holds the single-use decisions)."""
    existing = app.extensions.get(EXTENSION_KEY)
    if existing is None:
        existing = app.extensions[EXTENSION_KEY] = AIAuthorization()
    return existing


def _permissions(app, user) -> list[str]:
    from pgadmin.cdeadmin.workspace.shell_authority import SHELL_AUTHORITY_EXTENSION_KEY
    store = app.extensions[SHELL_AUTHORITY_EXTENSION_KEY]
    username = getattr(user, 'username', None) or getattr(user, 'email', None) or ''
    return [str(item) for item in (store.resolve_user_authorization(username, user).get('permissions') or [])]


def init_app(app) -> None:
    from flask import Blueprint, jsonify, request
    from flask_security import current_user
    from pgadmin.user_login_check import pga_login_required

    if 'cdeadmin_ai_governance' in app.blueprints:
        return
    api = Blueprint('cdeadmin_ai_governance', __name__)

    @api.route('/cdeadmin/ai/authorize', methods=['POST'])
    @pga_login_required
    def authorize():
        from pgadmin.cdeadmin.workspace.assets import service_for_app
        body = request.get_json(silent=True)
        if not isinstance(body, dict):
            return jsonify(success=0, errormsg='A JSON object is required.'), 400
        try:
            source = ProjectProfileSource(
                service_for_app(app), current_user.id, tuple(role.id for role in current_user.roles),
                str(body.get('projectKey') or ''))
            context = load_context(source, str(body.get('agentProfileId') or ''), str(body.get('connectorId') or ''))
            context['user'] = {'id': current_user.id, 'permissions': _permissions(app, current_user)}
            decision = authorization_for(app).evaluate(body.get('operation'), context)
        except ProfileNotFound as error:
            return jsonify(success=0, errormsg=str(error)), 404
        except GovernanceError as error:
            return jsonify(success=0, errormsg=str(error)), 400
        return jsonify(success=1, data=decision)

    app.register_blueprint(api)
