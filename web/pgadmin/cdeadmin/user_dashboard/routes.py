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


def _health(app, user_id):
    from pgadmin.cdeadmin.workspace.monitoring_host import MonitoringHost
    from .health import database_health
    hosts = {id(host): host for host in app.extensions.values() if isinstance(host, MonitoringHost)}
    return database_health(list(hosts.values()), user_id)


def _work_summary(app, user_id):
    from pgadmin.cdeadmin.work_store.routes import dashboard_summary
    return dashboard_summary(app, user_id)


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


def _server_of(endpoint):
    return (getattr(endpoint, 'legacy_server', None)
            or getattr(endpoint, 'legacy_shared_server', None))


def favourites_for_user(user_id):
    """The user's favourite connections: ``[{connection_id, name, engine}]``."""
    from pgadmin.cdeadmin.connection_state.runtime import describe_endpoint
    from pgadmin.cdeadmin.endpoints.favourites import is_favourite
    from pgadmin.model import EndpointProfile

    rows = []
    for endpoint in EndpointProfile.query.filter_by(user_id=user_id).all():
        server = _server_of(endpoint)
        try:
            if server is None or not is_favourite(server):
                continue
            item = describe_endpoint(endpoint)
        except Exception:  # noqa: BLE001
            continue
        rows.append({'connection_id': item['connection_id'],
                     'name': item['name'], 'engine': item['engine']})
    rows.sort(key=lambda row: row['name'].casefold())
    return rows


def my_work(user_id):
    """What the My work tile lists: recently used connections, then favourites.

    SQL, jobs, diagrams and projects join this list as their stores report."""
    from pgadmin.cdeadmin.connection_state.recents import recent_connections
    from pgadmin.cdeadmin.design_store import ActivityJournal

    entries = []
    for item in favourites_for_user(user_id):
        entries.append({'kind': 'favourite_connection',
                        'title': item['name'], 'engine': item['engine'],
                        'connection_id': item['connection_id']})
    for item in recent_connections(ActivityJournal(), user_id):
        entries.append({'kind': 'recent_connection', 'title': item['name'],
                        'engine': item['engine'], 'at': item['at'],
                        'connection_id': item['connection_id']})
    return entries


def _shell_store(app):
    from pgadmin.cdeadmin.workspace.shell_authority import store_for_app
    return store_for_app(app)


def _feed(app):
    from .attention import AttentionFeed
    feed = getattr(app, '_cdeadmin_attention_feed', None)
    if feed is None:
        feed = AttentionFeed(_shell_store(app))
        app._cdeadmin_attention_feed = feed
    return feed


def _state(app):
    """What the dashboard remembers between requests, in this process: the last good answer of each tile and the
    attention items each desktop has been told about."""
    from .alerts import AnnouncedItems
    from .view import LastGood
    state = getattr(app, '_cdeadmin_dashboard_state', None)
    if state is None:
        state = {'last_good': LastGood(), 'announced': AnnouncedItems()}
        app._cdeadmin_dashboard_state = state
    return state


def _local_now(tz_offset):
    """The user's local time: the browser's offset from UTC in minutes (``Date.getTimezoneOffset``), else this host's."""
    from datetime import datetime, timedelta, timezone
    if tz_offset is None:
        return datetime.now()
    return (datetime.now(timezone.utc) - timedelta(minutes=tz_offset)).replace(tzinfo=None)


def held_tile_permissions(user) -> frozenset:
    """The tile permissions this user holds. The product decides by the user's roles (``user.has_permission``; an Administrator holds
    all); a permission that cannot be decided is not held."""
    from .tiles import CATALOG
    check = getattr(user, 'has_permission', None)
    held = set()
    for tile in CATALOG:
        name = tile['permission']
        if not name or not callable(check):
            continue
        try:
            if check(name):
                held.add(name)
        except Exception:  # noqa: BLE001
            continue
    return frozenset(held)


def _layout_answer(layout, held=frozenset()):
    from .tiles import CATALOG
    # ``permitted`` is the host's answer; a tile the user may not see is listed as "hidden: permission needed" (decision 12).
    return {'layout': layout, 'catalog': [
        {'id': tile['id'], 'locked': tile['locked'], 'permission': tile['permission'],
         'permitted': not tile['permission'] or tile['permission'] in held}
        for tile in CATALOG]}


def init_app(app) -> None:
    """Register the blueprint (idempotent)."""
    from flask import Blueprint, jsonify
    from flask_security import current_user
    from pgadmin.user_login_check import pga_login_required

    if 'cdeadmin_user_dashboard' in app.blueprints:
        return
    api = Blueprint('cdeadmin_user_dashboard', __name__)

    # Connection changes that reach or leave a session go into the user's own
    # activity journal; recents are read back from it. Once per process.
    try:
        from pgadmin.cdeadmin.connection_state import journal_listener
        from pgadmin.cdeadmin.connection_state.runtime import service
        from pgadmin.cdeadmin.design_store import ActivityJournal
        if not getattr(service(), '_journal_subscribed', False):
            service().subscribe(journal_listener(ActivityJournal()))
            service()._journal_subscribed = True
    except Exception:  # noqa: BLE001 - recents are then simply empty
        app.logger.exception('The activity journal could not be attached')
    # Dropped and recovered connections raise and clear attention items (section 6). Once per process.
    try:
        from pgadmin.cdeadmin.connection_state.runtime import service
        from .attention import attention_listener
        if not getattr(service(), '_attention_subscribed', False):
            service().subscribe(attention_listener(_feed(app)))
            service()._attention_subscribed = True
    except Exception:  # noqa: BLE001 - the feed is then simply empty
        app.logger.exception('The attention feed could not be attached')

    @api.route('/cdeadmin/user_dashboard/summary', methods=['GET'])
    @pga_login_required
    def summary():
        from flask import request
        from .tiles import MODES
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
        mode = request.args.get('mode', 'open')
        if mode not in MODES:
            return jsonify(success=0, errormsg='The mode is open, resting, locked or minimised'), 400
        try:
            tz_offset = int(request.args['tz_offset']) if 'tz_offset' in request.args else None
        except ValueError:
            return jsonify(success=0, errormsg='tz_offset is whole minutes'), 400
        from .layout import get_layout
        from .view import build_view
        summary = build_summary(
            user=user, user_id=user_id, connection_state=states,
            recent_work=lambda: my_work(user_id), attention_feed=_feed(app),
            health=lambda: _health(app, user_id), work=lambda: _work_summary(app, user_id))
        state = _state(app)
        answer = build_view(
            summary, mode=mode, layout=get_layout(_shell_store(app), user_id), user_id=user_id,
            last_good=state['last_good'], announced=state['announced'], now=_local_now(tz_offset),
            notify=request.args.get('notify') in ('1', 'true'), permissions=held_tile_permissions(current_user))
        # Seeing the feed marks it seen (not acknowledged, and nothing is removed): only when the user is looking at it,
        # that is the open mode with the Needs attention tile in their dashboard.
        if mode == 'open' and any(tile['id'] == 'attention' and tile['state'] in ('ok', 'stale') for tile in answer['tiles']):
            _feed(app).mark_seen(user_id)
        return jsonify(success=1, data=answer)

    @api.route('/cdeadmin/connections/<int:server_id>/favourite',
               methods=['PUT'])
    @pga_login_required
    def set_favourite_route(server_id):
        from flask import request
        from pgadmin.cdeadmin.endpoints.favourites import set_favourite
        from pgadmin.model import Server, db

        body = request.get_json(silent=True) or {}
        if not isinstance(body.get('favourite'), bool):
            return jsonify(success=0, errormsg='favourite is true or false'), 400
        server = Server.query.filter_by(
            id=server_id, user_id=int(current_user.id)).first()
        if server is None:
            return jsonify(success=0, errormsg='Connection not found'), 404
        try:
            value = set_favourite(server, body['favourite'])
        except ValueError as error:
            return jsonify(success=0, errormsg=str(error)), 409
        db.session.commit()
        return jsonify(success=1, data={'server_id': server_id,
                                        'favourite': value})

    @api.route('/cdeadmin/connections/favourites', methods=['GET'])
    @pga_login_required
    def list_favourites():
        return jsonify(success=1, data={
            'favourites': favourites_for_user(int(current_user.id))})

    @api.route('/cdeadmin/user_dashboard/layout', methods=['GET'])
    @pga_login_required
    def get_layout_route():
        from .layout import get_layout
        return jsonify(success=1, data=_layout_answer(get_layout(_shell_store(app), current_user.id), held_tile_permissions(current_user)))

    @api.route('/cdeadmin/user_dashboard/layout', methods=['PUT'])
    @pga_login_required
    def put_layout_route():
        from flask import request
        from .layout import LayoutError, put_layout
        try:
            layout = put_layout(_shell_store(app), current_user.id, request.get_json(silent=True))
        except LayoutError as error:
            return jsonify(success=0, errormsg=str(error)), 400
        return jsonify(success=1, data=_layout_answer(layout, held_tile_permissions(current_user)))

    @api.route('/cdeadmin/user_dashboard/layout', methods=['DELETE'])
    @pga_login_required
    def reset_layout_route():
        from .layout import reset_layout
        return jsonify(success=1, data=_layout_answer(reset_layout(_shell_store(app), current_user.id), held_tile_permissions(current_user)))

    @api.route('/cdeadmin/user_dashboard/attention', methods=['GET'])
    @pga_login_required
    def list_attention_route():
        feed, user_id = _feed(app), int(current_user.id)
        return jsonify(success=1, data={'items': feed.items(user_id), 'summary': feed.summary(user_id)})

    @api.route('/cdeadmin/user_dashboard/attention/seen', methods=['POST'])
    @pga_login_required
    def mark_attention_seen_route():
        from flask import request
        body = request.get_json(silent=True) or {}
        ids = body.get('ids')
        if ids is not None and (not isinstance(ids, list) or any(not isinstance(i, str) for i in ids)):
            return jsonify(success=0, errormsg='ids is a list of item ids'), 400
        feed, user_id = _feed(app), int(current_user.id)
        feed.mark_seen(user_id, None if ids is None else set(ids))
        return jsonify(success=1, data={'summary': feed.summary(user_id)})

    @api.route('/cdeadmin/user_dashboard/attention/<item_id>/acknowledge', methods=['POST'])
    @pga_login_required
    def acknowledge_attention_route(item_id):
        from .attention import AttentionError
        feed, user_id = _feed(app), int(current_user.id)
        try:
            item = feed.acknowledge(user_id, item_id, getattr(current_user, 'username', None) or user_id)
        except AttentionError as error:
            return jsonify(success=0, errormsg=str(error)), 404
        return jsonify(success=1, data={'item': item, 'summary': feed.summary(user_id)})

    app.register_blueprint(api)
