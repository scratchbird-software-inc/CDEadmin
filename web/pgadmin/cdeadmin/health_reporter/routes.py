##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""The Health Reporter status routes (docs/HEALTH_REPORTER.md 5.6), ``/cdeadmin/health/...``, for signed-in users.

Read-only: the Status surface shows what the engine has kept in ``health.fdb`` and runs nothing. Importing a configuration and running the checks are
still the command-line commands (``commands.py``) until their own screens exist.
"""

from __future__ import annotations

from . import model, nagios_resolve, status_views
from .store import HealthStore


def load(store):
    """``(configuration, saved states, resolved objects)`` as the store holds them now."""
    definitions, main = store.configuration()
    resolved = nagios_resolve.resolve(definitions)
    options = {name: value for name, value, _line in (main.options if main else [])}
    config = model.build(resolved, options)
    config.commands = {name: (line, place) for name, (line, place) in config.commands.items()}
    return config, store.states(), resolved, bool(definitions)


def init_app(app) -> None:
    from flask import Blueprint, jsonify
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

    app.register_blueprint(api)
