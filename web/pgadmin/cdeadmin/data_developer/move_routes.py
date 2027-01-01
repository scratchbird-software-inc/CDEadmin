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

import base64

from . import move_export as me
from . import move_import as mi
from . import move_transfer as mt

WRITE = 'dd.move.write'
EXPORT = 'dd.move.export'
TRANSFER = 'dd.move.transfer'
TRANSFER_MAX_ROWS = 1_000_000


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


def read_tables(app, user_id, side: Mapping[str, Any], wanted: list, limit: int, structure: bool):
    """``(engine, [part])``: the rows (and, if asked, the definition) of each table, read on one read-only connection. Replaced in tests."""
    from .host import MaskedCopyRefused, catalog, open_side
    from .routes import _resolver
    try:
        provider, route, engine, schema = _resolver(app, user_id)(side, False)
        parts = []
        with open_side(provider, route, engine, schema, writing=False) as endpoint:
            known = {item['table']: item for item in catalog(endpoint, engine, schema)}
            for item in wanted:
                if item['table'] not in known:
                    raise me.ExportRefused('The database has no table %s.' % item['table'])
                names = [c['name'] for c in known[item['table']]['columns']]
                chosen = item.get('columns') or None
                if chosen and any(c not in names for c in chosen):
                    raise me.ExportRefused('The table %s has no column %s.' % (item['table'], next(c for c in chosen if c not in names)))
                parts.append({'table': item['table'], **me.read_rows(endpoint, item['table'], chosen, limit)})
            endpoint.end('rollback')
    except MaskedCopyRefused as error:
        raise me.ExportRefused(str(error)) from None
    except me.ExportRefused:
        raise
    except Exception:  # noqa: BLE001 - never what the driver said: it can name hosts, users and files
        raise me.ExportRefused('The rows could not be read from that database. Check that it is connected and that the account may read the table.') from None
    if structure:
        from .schema_compare import SchemaCompareRefused
        from . import source_control as sc, source_routes
        try:
            found, value, _warnings = source_routes.capture_snapshot(app, user_id, side)
            files = sc.layout(found, value)['files']
        except SchemaCompareRefused as error:
            raise me.ExportRefused(str(error)) from None
        for part in parts:
            match = [f for f in files if f['kind'] == 'table' and f['parts'] and f['parts'][-1] == part['table']]
            part['definition'] = match[0]['content'] if len(match) == 1 else None
    return engine, parts


def open_transfer(app, user_id, data: Mapping[str, Any], writing: bool):
    """A context manager that yields ``(source engine, target engine, source endpoint, target endpoint, [plan], total rows)`` with both sides open (the target for writing
    only when ``writing``) and the plan made from what the two databases say now. Replaced in tests."""
    from contextlib import ExitStack, contextmanager
    from .host import MaskedCopyRefused, catalog, open_side, require_transactional
    from .routes import _resolver

    @contextmanager
    def opened():
        tables, overrides = data.get('tables'), data.get('types') if isinstance(data.get('types'), dict) else {}
        if not isinstance(tables, list) or not tables or any(not isinstance(t, str) or not t for t in tables) or len(set(tables)) != len(tables):
            raise mt.TransferRefused('Choose the tables to transfer, each once.')
        resolve = _resolver(app, user_id)
        try:
            s_provider, s_route, s_engine, s_schema = resolve(data.get('source') or {}, False)
            t_provider, t_route, t_engine, t_schema = resolve(data.get('target') or {}, True)
        except MaskedCopyRefused as error:
            raise mt.TransferRefused(str(error)) from None
        place = ('host', 'port', 'database', 'filesystem_root')
        if s_engine == t_engine and (s_schema or '') == (t_schema or '') and all(s_route.get(k) == t_route.get(k) for k in place):
            raise mt.TransferRefused('The two connections reach the same database. Choose another target.')
        with ExitStack() as stack:
            try:
                source = stack.enter_context(open_side(s_provider, s_route, s_engine, s_schema, writing=False))
                target = stack.enter_context(open_side(t_provider, t_route, t_engine, t_schema, writing=writing))
                s_known = {i['table']: i for i in catalog(source, s_engine, s_schema)}
                t_known = {i['table']: i for i in catalog(target, t_engine, t_schema)}
            except MaskedCopyRefused as error:
                raise mt.TransferRefused(str(error)) from None
            except Exception:  # noqa: BLE001 - never what the driver said: it can name hosts, users and files
                raise mt.TransferRefused('One of the databases could not be read. Check that both are connected and that the accounts may read their catalogs.') from None
            missing = [t for t in tables if t not in s_known]
            if missing:
                raise mt.TransferRefused('The source has no table %s.' % missing[0])
            plans = [mt.plan_table(t, s_known[t]['columns'], t_engine, t_known[t]['columns'] if t in t_known else None, {str(k): v for k, v in overrides.items()},
                                   data.get('append') is True) for t in tables]
            appended = [p['table'] for p in plans if p['mode'] == 'append']
            if appended and writing:
                try:
                    require_transactional(target, t_engine, appended)
                except MaskedCopyRefused as error:
                    raise mt.TransferRefused(str(error)) from None
            from .copier import _count
            total = sum(_count(source, t) for t in tables)
            yield s_engine, t_engine, source, target, plans, total
            for side in (source, target):
                try:
                    side.end('rollback')
                except Exception:  # noqa: BLE001
                    pass
    return opened()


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
                     'unknown': 'The outcome is unknown. Studio has not retried and will not. Count the rows in the table before doing anything else.'}[result['outcome']]})

    @api.route(base + '/tables', methods=['POST'])
    @pga_login_required
    def tables():
        """The tables of a connected database and their columns, for choosing what to export. Reads the catalog only."""
        data = request.get_json(silent=True)
        try:
            from .host import MaskedCopyRefused, catalog, open_side
            from .routes import _resolver
            try:
                provider, route, engine, schema = _resolver(app, int(current_user.id))((data or {}).get('side') or {}, False)
                with open_side(provider, route, engine, schema, writing=False) as endpoint:
                    found = catalog(endpoint, engine, schema)
                    endpoint.end('rollback')
            except MaskedCopyRefused as error:
                raise me.ExportRefused(str(error)) from None
            except me.ExportRefused:
                raise
            except Exception:  # noqa: BLE001
                raise me.ExportRefused('The tables could not be read from that database. Check that it is connected and that the account may read its catalog.') from None
        except me.ExportRefused as error:
            return fail(error)
        return jsonify(success=1, data={'engine': engine, 'tables': found, 'can_export': holds(EXPORT), 'can_import': holds(WRITE)})

    @api.route(base + '/export', methods=['POST'])
    @pga_login_required
    def export():
        """Read the tables and return the file (base64) with what it holds. Reading data out needs ``dd.move.export`` (a proposed key)."""
        if not holds(EXPORT):
            return fail('You do not have the permission this needs (%s).' % EXPORT, 403)
        data = request.get_json(silent=True)
        data = data if isinstance(data, dict) else {}
        started = time.monotonic()
        user = int(current_user.id)
        try:
            wanted = data.get('tables')
            if not isinstance(wanted, list) or not wanted or any(not isinstance(t, dict) or not isinstance(t.get('table'), str) or not t['table'] for t in wanted):
                raise me.ExportRefused('Choose at least one table.')
            fmt = str(data.get('format') or '')
            me._check(fmt, wanted)
            limit = data.get('max_rows', me.MAX_ROWS)
            if not isinstance(limit, int) or isinstance(limit, bool) or not 1 <= limit <= me.MAX_ROWS:
                raise me.ExportRefused('The row limit is from 1 to %d.' % me.MAX_ROWS)
            engine, parts = read_tables(app, user, data.get('side') or {}, wanted, limit, fmt == 'sql' and data.get('structure') is True)
            built = me.build(fmt, engine, parts)
        except me.ExportRefused as error:
            return fail(error)
        from pgadmin.cdeadmin.workspace import activity_hooks
        activity_hooks.export_finished(user, 'ok', duration_ms=int((time.monotonic() - started) * 1000))
        name = (parts[0]['table'] if len(parts) == 1 else 'tables') + '.' + built['extension']
        return jsonify(success=1, data={'filename': name, 'mime': built['mime'], 'content': base64.b64encode(built['content']).decode('ascii'), 'rows': built['rows'],
            'truncated': built['truncated'], 'bytes': len(built['content']), 'engine': engine,
            'note': ('The rows of %s stop at the row limit; the tables hold more.' % ', '.join(built['truncated'])) if built['truncated'] else ''})

    def transfer_view(plans, total, s_engine, t_engine):
        lossy = [item for p in plans for item in p['lossy']]
        needs = [k for p in plans for k in p['needs_type']]
        return {'source_engine': s_engine, 'target_engine': t_engine, 'tables': plans, 'rows': total, 'lossy': lossy, 'needs_type': needs, 'not_carried': list(mt.NOT_CARRIED),
                'atomic': t_engine in mt.TRANSACTIONAL_DDL,
                'can_run': not needs and 0 < total <= TRANSFER_MAX_ROWS, 'limit': TRANSFER_MAX_ROWS}

    @api.route(base + '/transfer/plan', methods=['POST'])
    @pga_login_required
    def transfer_plan():
        """What a transfer would create and write, from what both databases say now. Nothing is written; the target is opened read-only."""
        data = request.get_json(silent=True)
        try:
            with open_transfer(app, int(current_user.id), data if isinstance(data, dict) else {}, False) as (s_engine, t_engine, _s, _t, plans, total):
                view = transfer_view(plans, total, s_engine, t_engine)
        except mt.TransferRefused as error:
            return fail(error)
        return jsonify(success=1, data={**view, 'can_transfer': holds(TRANSFER)})

    @api.route(base + '/transfer/run', methods=['POST'])
    @pga_login_required
    def transfer_run():
        if not holds(TRANSFER):
            return fail('You do not have the permission this needs (%s).' % TRANSFER, 403)
        data = request.get_json(silent=True)
        data = data if isinstance(data, dict) else {}
        user, started = int(current_user.id), time.monotonic()
        try:
            label = str(data.get('label') or '')
            if not label or str(data.get('typed') or '') != label:
                raise mt.TransferRefused('Type the name of the target database exactly to confirm: %s.' % label)
            with open_transfer(app, user, data, True) as (s_engine, t_engine, source, target, plans, total):
                view = transfer_view(plans, total, s_engine, t_engine)
                if view['needs_type']:
                    raise mt.TransferRefused('Choose a type for %s before running.' % view['needs_type'][0])
                if not total:
                    raise mt.TransferRefused('The tables hold no rows.')
                if total > TRANSFER_MAX_ROWS:
                    raise mt.TransferRefused('The tables hold %d rows; a transfer is limited to %d.' % (total, TRANSFER_MAX_ROWS))
                ran = mt.execute(source, target, t_engine, plans, int(data.get('batch') or mt.DEFAULT_BATCH))
        except mt.TransferRefused as error:
            return fail(error)
        from pgadmin.cdeadmin.workspace import activity_hooks
        activity_hooks.transfer_finished(user, ran['outcome'], duration_ms=int((time.monotonic() - started) * 1000))
        note = {'ok': 'The tables were written in %s.' % ('one transaction' if view['atomic'] else 'steps'),
                'failed': 'The transfer failed. ' + ('Nothing was kept.' if not ran['not_dropped'] else 'These tables were created and could not be removed: %s.' % ', '.join(ran['not_dropped'])),
                'unknown': 'The outcome is unknown. Studio has not retried and will not, and has dropped nothing. Look at the target database before doing anything else.'}[ran['outcome']]
        return jsonify(success=1, data={**ran, 'note': note, 'lossy': view['lossy'], 'not_carried': view['not_carried']})

    from . import resume_routes
    resume_routes.add(api, base, lambda *a, **k: open_transfer(*a, **k), app, holds, fail, jsonify, request, current_user, transfer_view)

    app.register_blueprint(api)
