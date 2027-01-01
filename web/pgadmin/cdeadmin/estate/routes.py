##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""``GET /cdeadmin/estate`` and ``/cdeadmin/estate/records``: the user's connections with version support and backup proof."""

from __future__ import annotations

from datetime import date, datetime, timezone


def engine_of(profile_id: str) -> str:
    return str(profile_id or '').split('-')[0]


def pg_version_text(number) -> str | None:
    """``180003`` as ``18.3``: the form the server reports through the connection (major * 10000 + minor, from version 10)."""
    if isinstance(number, bool) or not isinstance(number, int) or number < 100000:
        return None
    return f'{number // 10000}.{number % 10000}'


def estate_rows(servers, newest, today: date, connected_version=None) -> list[dict]:
    """One row per connection, none left out. ``newest`` is ``BackupRecords.latest``.

    ``connected_version(server)`` gives the version an open inherited PostgreSQL connection reports, or ``None``."""
    from .support import support_of
    rows = []
    for server in servers:
        profile = getattr(server, 'endpoint_profile', None)
        # A registration without a provider profile is an inherited PostgreSQL one: listed, its version not verified.
        engine = engine_of(profile.profile_id) if profile is not None else 'postgresql'
        identity = getattr(profile, 'runtime_identity', None)
        version = getattr(identity, 'verified_runtime_version', None)
        if profile is None and version is None and connected_version is not None:
            version = connected_version(server)
        proof = newest.get(server.id, {})
        rows.append({'server_id': server.id, 'name': server.name, 'engine': engine, 'version': version,
                     'support': support_of(engine, version, today),
                     'last_backup': proof.get('backup'), 'last_restore_test': proof.get('restore_test')})
    rank = {'ended': 0, 'ending': 1, 'unknown': 2, 'supported': 3}
    rows.sort(key=lambda row: (rank[row['support']['state']], row['name'].casefold()))
    return rows


def init_app(app) -> None:
    """Register the blueprint (idempotent)."""
    from flask import Blueprint, jsonify, request
    from flask_security import current_user
    from pgadmin.user_login_check import pga_login_required
    from pgadmin.cdeadmin.work_store.store import WorkStoreError

    if 'cdeadmin_estate' in app.blueprints:
        return
    api = Blueprint('cdeadmin_estate', __name__)

    def records():
        from .records import BackupRecords
        found = app.extensions.get('cdeadmin_backup_records')
        if found is None:
            found = app.extensions['cdeadmin_backup_records'] = BackupRecords()
        return found

    def own(server_id):
        from pgadmin.model import Server
        return Server.query.filter_by(id=server_id, user_id=current_user.id).first()

    def connected_version(server):
        """What the open connection of an inherited PostgreSQL registration reports; nothing when it is not connected."""
        try:
            from pgadmin.utils.driver.registry import DriverRegistry
            manager = DriverRegistry.get('psycopg3').connection_manager(server.id)
            return pg_version_text(manager.version) if manager.connected() else None
        except Exception:  # noqa: BLE001 - not connected or no manager: say not verified, never guess
            return None

    @api.route('/cdeadmin/estate', methods=['GET'])
    @pga_login_required
    def estate():
        from pgadmin.model import Server
        from pgadmin.cdeadmin.providers.postgresql.support_policy import POLICY_READ_ON
        from .support import READ_ON
        try:
            rows = estate_rows(Server.query.filter_by(user_id=current_user.id).all(), records().latest(current_user.id),
                               datetime.now(timezone.utc).date(), connected_version=connected_version)
        except Exception:  # noqa: BLE001 - say so; never an empty estate that looks complete
            app.logger.exception('The estate could not be read')
            return jsonify(success=0, errormsg='The estate could not be read.'), 503
        return jsonify(success=1, data={'rows': rows, 'support_dates_read_on': min(READ_ON, POLICY_READ_ON).isoformat()})

    @api.route('/cdeadmin/estate/records', methods=['GET', 'POST'])
    @pga_login_required
    def backup_records():
        try:
            if request.method == 'GET':
                return jsonify(success=1, data=records().list(current_user.id, request.args.get('sid', type=int)))
            body = request.get_json(silent=True)
            if not isinstance(body, dict) or set(body) - {'sid', 'database', 'kind', 'result', 'happened_at', 'detail'} \
                    or not isinstance(body.get('sid'), int) or own(body['sid']) is None:
                return jsonify(success=0, errormsg='Choose one of your connections.'), 400
            # A person's entry is always marked as made outside Studio.
            return jsonify(success=1, data=records().add(
                current_user.id, body['sid'], body.get('kind'), body.get('result'), database=body.get('database'),
                source='outside', detail=body.get('detail'), happened_at=body.get('happened_at')))
        except WorkStoreError as error:
            return jsonify(success=0, errormsg=str(error)), 400

    def environment_path():
        from .environments import EnvironmentPath
        found = app.extensions.get('cdeadmin_environment_path')
        if found is None:
            found = app.extensions['cdeadmin_environment_path'] = EnvironmentPath()
        return found

    def environments_view(stored):
        from pgadmin.model import Server
        from pgadmin.cdeadmin.endpoints.environment_tags import get_environment_tag
        from .environments import describe
        servers = Server.query.filter_by(user_id=current_user.id).all()
        return describe(stored, [(server.id, server.name, get_environment_tag(server)) for server in servers])

    @api.route('/cdeadmin/environments', methods=['GET', 'PUT', 'DELETE'])
    @pga_login_required
    def environments():
        try:
            path = environment_path()
            if request.method == 'GET':
                stored = path.get(current_user.id)
            elif request.method == 'DELETE':
                stored = path.reset(current_user.id)
            else:
                body = request.get_json(silent=True)
                if not isinstance(body, dict) or set(body) != {'path'}:
                    return jsonify(success=0, errormsg='Send the path as a list of environment names.'), 400
                stored = path.set(current_user.id, body['path'])
            return jsonify(success=1, data=environments_view(stored))
        except WorkStoreError as error:
            return jsonify(success=0, errormsg=str(error)), 400
        except Exception:  # noqa: BLE001 - say so; never a default path that looks like the user's own
            app.logger.exception('The environments could not be read')
            return jsonify(success=0, errormsg='The environments could not be read.'), 503

    app.register_blueprint(api)
