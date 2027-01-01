##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Routes of the Replication history page (docs/DATA_DEVELOPER.md DD-REP): ``/cdeadmin/data_developer/replication/...``. Reading a server is read only; observing writes only Studio's own store, so
the sign-in is enough. The failover plan is a plan and runs nothing."""

from __future__ import annotations

from . import repl_history as rh, repl_store


def key_of(side):
    return '%s:%s' % (side.get('sid'), side.get('database_target_id') or '')


def schedule_key(sid) -> str:
    """Where the lag limit of a server's *schedule* is kept (beside the server's own limit, which the page sets): a schedule has its own."""
    return 'schedule:%s' % sid


def check_limit(value):
    try:
        number = float(value)
    except (TypeError, ValueError):
        number = -1
    if not 0 < number <= 86400 * 7:
        from .host import MaskedCopyRefused
        raise MaskedCopyRefused('The lag limit is a number of seconds above 0 and up to a week.')
    return number


def observe_side(app, owner, side, store, lag_seconds=None, scheduled=False):
    """Read the server now, keep the observation and the events that differ from the last one. Used by the page and by a scheduled observation."""
    from .routes import _discover
    key = key_of(side)
    if lag_seconds is not None:
        try:
            value = float(lag_seconds)
        except (TypeError, ValueError):
            value = -1
        if not 0 < value <= 86400 * 7:
            from .host import MaskedCopyRefused
            raise MaskedCopyRefused('The lag limit is a number of seconds above 0 and up to a week.')
    found = _discover(app, owner, side, 'replication')            # the server's own permission check (read access to a server that is yours to use) comes before anything is kept
    if lag_seconds is not None:
        store.set_lag_seconds(owner, key, value)
    limit = store.lag_seconds(owner, key, rh.DEFAULT_LAG_SECONDS)
    own = store.lag_seconds(owner, schedule_key(side.get('sid')), None)                                  # the schedule's own limit, when it has one
    summary = rh.summarise(found)
    events = rh.events_between(store.last(owner, key), summary, own if scheduled and own else limit)
    store.record(owner, key, str(side.get('label') or key)[:200], summary, events)
    from . import dd_attention
    dd_attention.sync_replication(app, owner, key, str(side.get("label") or key)[:80], summary, own or limit, events)
    return {'discovery': found, 'summary': summary, 'events': events, 'lag_seconds': limit}


def init_app(app) -> None:
    from flask import Blueprint, jsonify, request
    from flask_security import current_user
    from pgadmin.user_login_check import pga_login_required

    if 'cdeadmin_repl' in app.blueprints:
        return
    api = Blueprint('cdeadmin_repl', __name__)
    base = '/cdeadmin/data_developer/replication'

    def guarded(action):
        from .host import MaskedCopyRefused
        data = request.get_json(silent=True)
        data = data if isinstance(data, dict) else {}
        try:
            side = data.get('side') or {}
            if not isinstance(side, dict) or side.get('sid') is None:
                raise MaskedCopyRefused('Choose a connected server.')
            return jsonify(success=1, data=action(data, side, int(current_user.id), repl_store.shared_store()))
        except (MaskedCopyRefused, rh.PlanRefused) as error:
            return jsonify(success=0, errormsg=str(error)), 400

    def read(owner, side):
        from .routes import _discover
        return _discover(app, owner, side, 'replication')

    @api.route(base + '/observe', methods=['POST'])
    @pga_login_required
    def observe():
        """Read the server now, keep the observation and the events that differ from the last one."""
        def work(data, side, owner, store):
            return observe_side(app, owner, side, store, data.get('lag_seconds'))
        return guarded(work)

    @api.route(base + '/history', methods=['POST'])
    @pga_login_required
    def history():
        def work(data, side, owner, store):
            key = key_of(side)
            return {**store.history(owner, key, int(data.get('limit') or 60)), 'lag_seconds': store.lag_seconds(owner, key, rh.DEFAULT_LAG_SECONDS)}
        return guarded(work)

    @api.route(base + '/plan', methods=['POST'])
    @pga_login_required
    def plan():
        """A failover plan for promoting the chosen replica, from a fresh reading of it. Nothing is run."""
        def work(_data, side, owner, store):
            return rh.plan_failover(read(owner, side), store.lag_seconds(owner, key_of(side), rh.DEFAULT_LAG_SECONDS))
        return guarded(work)

    app.register_blueprint(api)
