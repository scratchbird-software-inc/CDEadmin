##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Routes of the Move data wizard (docs/DATA_DEVELOPER.md DD-IO, DD-D18): ``/cdeadmin/data_developer/move/...``. Import is built; export and transfer are not."""

from __future__ import annotations

import time
from typing import Any, Mapping

from . import move_import as mi

WRITE = 'dd.move.write'


def table_columns(app, user_id, side: Mapping[str, Any], table: str):
    """``(engine, [columns of the table])`` read from the connected database, or a refusal. Replaced in tests."""
    from .host import MaskedCopyRefused, catalog, open_side
    from .routes import _resolver
    try:
        provider, route, engine, schema = _resolver(app, user_id)(side, False)
        with open_side(provider, route, engine, schema, writing=False) as endpoint:
            found = {item['table']: item for item in catalog(endpoint, engine, schema)}
            endpoint.end('rollback')
    except MaskedCopyRefused as error:
        raise mi.ImportRefused(str(error)) from None
    except Exception:  # noqa: BLE001 - never what the driver said: it can name hosts, users and files
        raise mi.ImportRefused('The tables could not be read from that database. Check that it is connected and that the account may read its catalog.') from None
    if table not in found:
        raise mi.ImportRefused('The database has no table %s.' % table)
    return engine, found[table]['columns']


def write_rows(app, user_id, side: Mapping[str, Any], engine: str, table: str, columns: list, rows: list) -> dict[str, Any]:
    """Write the rows in one transaction: ``{'outcome': ok|failed|unknown, 'written', 'error'}``. Replaced in tests."""
    from .copier import _failure
    from .host import MaskedCopyRefused, open_side, require_transactional
    from .routes import _resolver
    try:
        provider, route, found, schema = _resolver(app, user_id)(side, True)
        if found != engine:
            raise mi.ImportRefused('The database changed engine since the preview. Preview again.')
        opened = open_side(provider, route, found, schema, writing=True)
        endpoint = opened.__enter__()
    except MaskedCopyRefused as error:
        raise mi.ImportRefused(str(error)) from None
    except mi.ImportRefused:
        raise
    except Exception:  # noqa: BLE001
        raise mi.ImportRefused('The target could not be opened for writing. Nothing was written.') from None
    try:
        try:
            require_transactional(endpoint, found, [table])
        except MaskedCopyRefused as error:
            raise mi.ImportRefused(str(error)) from None
        try:
            written = mi.insert(endpoint, table, columns, rows)
        except Exception as error:  # noqa: BLE001 - the database refused a row or a chunk: nothing is kept
            try:
                endpoint.end('rollback')
            except Exception:  # noqa: BLE001
                return {'outcome': 'unknown', 'written': None, 'error': {'error_type': 'RollbackNotConfirmed'}}
            return {'outcome': 'failed', 'written': 0, 'error': {**_failure(error), 'message': str(error)[:300]}}
        try:
            endpoint.end('commit')
        except Exception:  # noqa: BLE001 - a commit that did not answer may have happened
            return {'outcome': 'unknown', 'written': None, 'error': {'error_type': 'CommitNotConfirmed'}}
        return {'outcome': 'ok', 'written': written, 'error': None}
    finally:
        try:
            opened.__exit__(None, None, None)
        except Exception:  # noqa: BLE001
            pass


def init_app(app) -> None:
    from flask import Blueprint, jsonify, request
    from flask_security import current_user
    from pgadmin.user_login_check import pga_login_required

    if 'cdeadmin_move_data' in app.blueprints:
        return
    api = Blueprint('cdeadmin_move_data', __name__)
    base = '/cdeadmin/data_developer/move'

    def holds(permission):
        check = getattr(current_user, 'has_permission', None)
        try:
            return bool(check(permission)) if callable(check) else False
        except Exception:  # noqa: BLE001
            return False

    def fail(message, status=400):
        return jsonify(success=0, errormsg=str(message)), status

    def prepared():
        data = request.get_json(silent=True)
        data = data if isinstance(data, dict) else {}
        user = int(current_user.id)
        side, table = data.get('side') or {}, str(data.get('table') or '')
        if not table:
            raise mi.ImportRefused('Choose the table to import into.')
        parsed = mi.read_file(mi.decode(data.get('content')), str(data.get('format') or ''), data.get('sheet') or None)
        engine, columns = table_columns(app, user, side, table)
        mapping = data.get('mapping') if isinstance(data.get('mapping'), dict) else mi.suggest_mapping(parsed['columns'], columns)
        done = mi.prepare(parsed, columns, mapping, data.get('empty_text_null') is True)
        return data, user, side, table, engine, columns, parsed, mapping, done

    @api.route(base + '/import/preview', methods=['POST'])
    @pga_login_required
    def preview():
        """Read, map and convert; write nothing. The answer is what a run would do."""
        try:
            data, _user, _side, table, engine, columns, parsed, mapping, done = prepared()
        except mi.ImportRefused as error:
            return fail(error)
        return jsonify(success=1, data={
            'engine': engine, 'table': table, 'file_columns': parsed['columns'], 'sheets': parsed['sheets'], 'file_rows': len(parsed['rows']), 'columns': columns, 'mapping': mapping,
            'will_write': len(done['rows']), 'rejected_count': done['rejected_count'], 'rejected': done['rejected'], 'unmapped_required': done['unmapped'],
            'sample': {'columns': done['columns'], 'rows': [[None if v is None else str(v) for v in row] for row in done['rows'][:10]]},
            'on_error': 'stop or skip: with stop, nothing is written when any row is rejected.',
            'notes': ['Rows are only added; existing rows are never changed.'] + (['%d NOT NULL column(s) have no source and take the database default: %s.' % (len(done['unmapped']), ', '.join(done['unmapped'][:6]))] if done['unmapped'] else [])})

    @api.route(base + '/import/run', methods=['POST'])
    @pga_login_required
    def run():
        if not holds(WRITE):
            return fail('You do not have the permission this needs (%s).' % WRITE, 403)
        started = time.monotonic()
        try:
            data, user, side, table, engine, _columns, _parsed, _mapping, done = prepared()
            skip = data.get('on_error') == 'skip'
            if done['rejected_count'] and not skip:
                raise mi.ImportRefused('%d row(s) were rejected, so nothing was written. Fix the file, or choose to skip the rejected rows.' % done['rejected_count'])
            if not done['rows']:
                raise mi.ImportRefused('No row is left to write.')
            if str(data.get('typed') or '') != str(data.get('label') or '') or not data.get('label'):
                raise mi.ImportRefused('Type the name of the database exactly to confirm: %s.' % (data.get('label') or ''))
            result = write_rows(app, user, side, engine, table, done['columns'], done['rows'])
        except mi.ImportRefused as error:
            return fail(error)
        from pgadmin.cdeadmin.workspace import activity_hooks
        activity_hooks.import_finished(user, result['outcome'], duration_ms=int((time.monotonic() - started) * 1000))
        return jsonify(success=1, data={**result, 'table': table, 'rejected_count': done['rejected_count'], 'rejected': done['rejected'], 'skipped': done['rejected_count'],
            'note': {'ok': 'The rows were written in one transaction.', 'failed': 'The database refused the rows. Nothing was written.',
                     'unknown': 'The outcome is unknown. Robin has not retried and will not. Count the rows in the table before doing anything else.'}[result['outcome']]})

    app.register_blueprint(api)
