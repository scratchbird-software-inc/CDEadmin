##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""The masked copy routes (docs/DATA_DEVELOPER.md DD-TD-03 to DD-TD-05), for the signed-in user's own registered servers.

``POST /cdeadmin/data_developer/masked_copy/{tables,suggest,check,run}``. A side is ``{sid, database_target_id, schema}``: a server the
user owns (or, for the source only, a shared one) and the database on it. Nothing here accepts a connection string, a path or a
credential; the connection is the registration's own, opened through its provider.
"""

from __future__ import annotations

import contextlib
import threading

import time


def provider_classes() -> dict:
    from ..providers.duckdb.provider import DuckDBPilotProvider
    from ..providers.firebird.provider import FirebirdProvider
    from ..providers.mysql_family.provider import MariaDBPilotProvider, MySQLPilotProvider
    from ..providers.postgresql.provider import PostgreSQLProvider
    from ..providers.sqlite.provider import SQLiteProvider
    return dict(postgresql=PostgreSQLProvider, duckdb=DuckDBPilotProvider, sqlite=SQLiteProvider, mysql=MySQLPilotProvider, mariadb=MariaDBPilotProvider, firebird=FirebirdProvider)


def engine_of(provider) -> str | None:
    return next((name for name, cls in provider_classes().items() if isinstance(provider, cls)), None)


_forced = threading.local()


@contextlib.contextmanager
def forced_resolver(resolve):
    """Within this block every ``_resolver`` is ``resolve(side, writing)``: a scheduled run opens its databases from delegated authority, never from a logged-in session."""
    before = getattr(_forced, 'resolve', None)
    _forced.resolve = resolve
    try:
        yield
    finally:
        _forced.resolve = before


def _resolver(app, user_id):
    forced = getattr(_forced, 'resolve', None)
    if forced is not None:
        return forced
    from ..workspace.security_authority import _resolve_server_record
    from ..workspace.service import service_for_app
    from .host import MaskedCopyRefused

    def resolve(side, writing):
        try:
            sid = int(side.get('sid'))
        except (TypeError, ValueError):
            raise MaskedCopyRefused('Choose a registered server.') from None
        server = _resolve_server_record(sid)
        if server is None:
            raise MaskedCopyRefused('That server was not found or is not yours to use.')
        if writing and getattr(server, 'user_id', None) != user_id:
            raise MaskedCopyRefused('Only the owner of a server may write to it.')
        target = side.get('database_target_id') or None
        try:
            service = service_for_app(app)
            context, endpoint, _root = service.endpoint_service.workspace(server, database_target_id=target)
            provider = service.endpoint_service.provider_registry.resolve(context).instance
        except Exception:  # noqa: BLE001 - say what to do, never what the driver said
            raise MaskedCopyRefused('This server is not available for a masked copy: it must be a provider endpoint (a PostgreSQL '
                                    'registration still served by the inherited tree is not).') from None
        engine = engine_of(provider)
        if engine is None:
            raise MaskedCopyRefused('A masked copy is not available for this engine yet.')
        try:
            provider.permissions.require('data_write' if writing else 'data_read', 'resource')
            if writing:
                provider.permissions.require('execute')
        except Exception:  # noqa: BLE001
            raise MaskedCopyRefused('You do not have the permission this needs on that server.') from None
        return provider, endpoint['route'], engine, side.get('schema') or None
    return resolve


def _capture(app, user_id):
    """``capture(side) -> (engine, resources, complete)``: the engine's own catalog capture, behind the same checks as a read of the data."""
    from .schema_compare import SchemaCompareRefused
    resolve = _resolver(app, user_id)

    def capture(side):
        try:
            provider, route, engine, _schema = resolve(side, False)
        except Exception as error:  # noqa: BLE001 - the resolver's refusals are written to be shown
            raise SchemaCompareRefused(str(error)) from None
        try:
            if engine == 'firebird':
                return engine, provider.list_resources({'route': route}), True
            found = provider.capture_catalog(route, include_system=False)
            return engine, found['resources'], found.get('complete', True) is not False
        except Exception:  # noqa: BLE001 - never what the driver said: it can name hosts, users and files
            raise SchemaCompareRefused('The schema could not be read from that database. Check that it is connected and that the account '
                                       'may read its catalog.') from None
    return capture


def _discover(app, user_id, side, what):
    """What one connected server says about its replication or change capture. Read only."""
    from . import cdc, replication
    from .host import MaskedCopyRefused
    try:
        provider, route, engine, _schema = _resolver(app, user_id)(side, False)
        if what == 'cdc':
            return cdc.discover_side(provider, route, engine)
        return replication.discover_side(provider, route, engine, str(side.get('label') or 'This server'))
    except MaskedCopyRefused:
        raise
    except Exception:  # noqa: BLE001 - never what the driver said: it can name hosts, users and files
        raise MaskedCopyRefused('The server could not be read. Check that it is connected.') from None


def _endpoints(app, user_id, connections):
    """Which of the person's connected databases the host can serve, with their engine: ``[{sid, database_target_id, label, engine}]``."""
    resolve = _resolver(app, user_id)
    found = []
    for item in connections[:200]:
        if not isinstance(item, dict):
            continue
        try:
            _provider, _route, engine, _schema = resolve(item, False)
        except Exception:  # noqa: BLE001 - a connection the host cannot serve is simply not offered
            continue
        found.append({'sid': int(item['sid']), 'database_target_id': item.get('database_target_id') or None,
                      'label': str(item.get('label') or '')[:200] or 'Database %s' % item['sid'], 'engine': engine})
    return found


def _engine_of(server):
    """The engine id of a registered server: its provider profile, or PostgreSQL for an inherited-tree registration."""
    from ..endpoints import registration_profile_for_endpoint
    endpoint = getattr(server, 'endpoint_profile', None)
    if endpoint is not None and getattr(endpoint, 'provider_version', None) is not None:
        try:
            return str(registration_profile_for_endpoint(endpoint).get('engine_id') or '').lower() or None
        except Exception:  # noqa: BLE001
            return None
    return 'postgresql'


def test_data_tool_of(engine_id):
    """``{engine, tab, label}`` of the database-scope test-data tool in the engine's ``tools.json``, or None."""
    from ..ui_descriptors import UIDescriptorError, UIDescriptorService
    try:
        tools = UIDescriptorService().engine(str(engine_id or ''))['tools']
    except (UIDescriptorError, KeyError):
        return None
    for tool in tools:
        if (tool.get('scope') == 'database' and tool.get('handler') == 'open_workspace'
                and str(tool.get('command_id', '')).endswith('.test_data') and (tool.get('arguments') or {}).get('tab')):
            return {'engine': engine_id, 'tab': tool['arguments']['tab'], 'label': str(tool.get('label') or 'Test data').rstrip('.')}
    return None


def init_app(app) -> None:
    """Register the blueprint (idempotent)."""
    from flask import Blueprint, jsonify, request
    from flask_security import current_user
    from pgadmin.user_login_check import pga_login_required

    from .host import MaskedCopyRefused, MaskedCopyService

    if 'cdeadmin_masked_copy' in app.blueprints:
        return
    api = Blueprint('cdeadmin_masked_copy', __name__)
    base = '/cdeadmin/data_developer/masked_copy'

    def body():
        data = request.get_json(silent=True)
        return data if isinstance(data, dict) else {}

    def serve(action):
        user = int(current_user.id)
        started = time.monotonic()

        def journal(_kind, outcome):
            from ..workspace import activity_hooks
            activity_hooks.masked_copy_finished(user, outcome, duration_ms=int((time.monotonic() - started) * 1000))
        service = MaskedCopyService(_resolver(app, user), journal=journal)
        try:
            return jsonify(success=1, data=action(service, body()))
        except MaskedCopyRefused as error:
            return jsonify(success=0, errormsg=str(error)), 400

    @api.route('/cdeadmin/data_developer/streams', methods=['GET'])
    @pga_login_required
    def streams():
        """The person's own data-moving work, grouped for the Streams board. Read from their own journal only."""
        from ..design_store.activity_journal import shared_journal
        from .streams import KINDS, build_streams
        entries = shared_journal().entries(int(current_user.id), kinds=list(KINDS), limit=200)
        return jsonify(success=1, data=build_streams(entries))

    @api.route('/cdeadmin/data_developer/test_data_tool', methods=['POST'])
    @pga_login_required
    def test_data_tool():
        """The test-data tool the engine's descriptor declares for a registered server, so the screen opens the dialog the tools menu opens."""
        from ..workspace.security_authority import _resolve_server_record
        try:
            sid = int(body().get('sid'))
        except (TypeError, ValueError):
            return jsonify(success=0, errormsg='Choose a registered server.'), 400
        server = _resolve_server_record(sid)
        if server is None:
            return jsonify(success=0, errormsg='That server was not found or is not yours to use.'), 400
        tool = test_data_tool_of(_engine_of(server))
        if tool is None:
            return jsonify(success=0, errormsg='This engine has no test-data tool.'), 400
        return jsonify(success=1, data=tool)

    @api.route(base + '/tables', methods=['POST'])
    @pga_login_required
    def tables():
        return serve(lambda service, data: service.tables(data.get('source') or {}))

    @api.route(base + '/suggest', methods=['POST'])
    @pga_login_required
    def suggest():
        return serve(lambda service, data: service.suggest(data.get('source') or {}, data.get('tables') or []))

    @api.route(base + '/check', methods=['POST'])
    @pga_login_required
    def check():
        return serve(lambda service, data: service.check(data))

    @api.route(base + '/run', methods=['POST'])
    @pga_login_required
    def run():
        return serve(lambda service, data: service.run(data))

    def compare(action):
        from .schema_compare import SchemaCompare, SchemaCompareRefused
        try:
            return jsonify(success=1, data=action(SchemaCompare(_capture(app, int(current_user.id))), body()))
        except SchemaCompareRefused as error:
            return jsonify(success=0, errormsg=str(error)), 400

    @api.route('/cdeadmin/data_developer/endpoints', methods=['POST'])
    @pga_login_required
    def endpoints():
        return jsonify(success=1, data=_endpoints(app, int(current_user.id), body().get('connections') or []))

    @api.route('/cdeadmin/data_developer/schema_compare/capture', methods=['POST'])
    @pga_login_required
    def compare_capture():
        return compare(lambda host, data: host.capture(data.get('side') or {}))

    @api.route('/cdeadmin/data_developer/schema_compare/check_target', methods=['POST'])
    @pga_login_required
    def compare_check_target():
        return compare(lambda host, data: host.check_target(data.get('side') or {}, str(data.get('revision') or '')))

    @api.route('/cdeadmin/data_developer/schema_compare/render', methods=['POST'])
    @pga_login_required
    def compare_render():
        from .schema_compare import render
        return compare(lambda _host, data: render(str(data.get('engine') or ''), data.get('operation') or {}, data.get('source'),
                                                  data.get('parentInTarget') is True,
                                                  str(data.get('sourceEngine') or '') or None))

    def discovery(what):
        try:
            return jsonify(success=1, data=_discover(app, int(current_user.id), body().get('side') or {}, what))
        except MaskedCopyRefused as error:
            return jsonify(success=0, errormsg=str(error)), 400

    @api.route('/cdeadmin/data_developer/replication/discover', methods=['POST'])
    @pga_login_required
    def replication_discover():
        return discovery('replication')

    @api.route('/cdeadmin/data_developer/cdc/discover', methods=['POST'])
    @pga_login_required
    def cdc_discover():
        return discovery('cdc')

    app.register_blueprint(api)
