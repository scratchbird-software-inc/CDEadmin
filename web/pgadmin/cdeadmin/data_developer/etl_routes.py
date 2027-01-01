##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Routes of the Pipelines page (docs/DATA_DEVELOPER.md DD-ETL): ``/cdeadmin/data_developer/etl/...``.

Saving and previewing need only the sign-in (a definition is the person's own and a preview reads and writes nothing); running needs ``dd.etl.run`` (a proposed key), the target's
name typed and, for a pipeline that replaces the target's rows, an explicit confirmation. A run is recorded when it starts and when it ends. Running *on a schedule, while Studio
is locked, with delegated credentials* (the report scheduler's pattern) is **not built**: a run here is started by a person and uses that person's access.
"""

from __future__ import annotations

import time
from typing import Any, Mapping

from . import etl, etl_store

RUN = 'dd.etl.run'
PREVIEW_ROWS = 1000


def read_table(app, user_id, spec: Mapping[str, Any], limit: int):
    """``(engine, columns, rows)`` of one table, or a refusal if it holds more than ``limit`` rows. Replaced in tests."""
    from .host import MaskedCopyRefused, open_side
    from .move_export import read_rows
    from .routes import _resolver
    try:
        provider, route, engine, schema = _resolver(app, user_id)({**spec['side'], 'schema': spec['side'].get('schema')}, False)
        with open_side(provider, route, engine, schema, writing=False) as endpoint:
            got = read_rows(endpoint, spec['table'], None, limit)
            endpoint.end('rollback')
    except MaskedCopyRefused as error:
        raise etl.PipelineRefused(str(error)) from None
    except Exception:  # noqa: BLE001 - never what the driver said: it can name hosts, users and files
        raise etl.PipelineRefused('The table %s could not be read. Check that %s is connected and that the account may read the table.' % (spec['table'], spec.get('label') or 'the database')) from None
    return engine, got['columns'], got['rows'], got['truncated']


def target_columns(app, user_id, spec: Mapping[str, Any]):
    """``(engine, [column])`` of the target table. Replaced in tests."""
    from .host import MaskedCopyRefused, catalog, open_side
    from .routes import _resolver
    try:
        provider, route, engine, schema = _resolver(app, user_id)(spec['side'], False)
        with open_side(provider, route, engine, schema, writing=False) as endpoint:
            found = {i['table']: i for i in catalog(endpoint, engine, schema)}
            endpoint.end('rollback')
    except MaskedCopyRefused as error:
        raise etl.PipelineRefused(str(error)) from None
    except Exception:  # noqa: BLE001
        raise etl.PipelineRefused('The target database could not be read. Check that it is connected and that the account may read its catalog.') from None
    if spec['table'] not in found:
        raise etl.PipelineRefused('The target database has no table %s. A pipeline writes to a table that exists.' % spec['table'])
    return engine, found[spec['table']]['columns']


def write_target(app, user_id, spec: Mapping[str, Any], engine: str, columns: list, rows: list, mode: str) -> dict:
    """Write the rows in one transaction (``replace`` empties the table first): ``{'outcome': ok|failed|unknown, 'written', 'error'}``. Replaced in tests."""
    from .copier import _failure
    from .host import MaskedCopyRefused, open_side, require_transactional
    from .move_import import insert
    from .routes import _resolver
    try:
        provider, route, found, schema = _resolver(app, user_id)(spec['side'], True)
        if found != engine:
            raise etl.PipelineRefused('The target changed engine since the preview.')
        opened = open_side(provider, route, found, schema, writing=True)
        endpoint = opened.__enter__()
    except MaskedCopyRefused as error:
        raise etl.PipelineRefused(str(error)) from None
    except etl.PipelineRefused:
        raise
    except Exception:  # noqa: BLE001
        raise etl.PipelineRefused('The target could not be opened for writing. Nothing was written.') from None
    try:
        try:
            require_transactional(endpoint, found, [spec['table']])
        except MaskedCopyRefused as error:
            raise etl.PipelineRefused(str(error)) from None
        try:
            if mode == 'replace':
                cursor = endpoint.cursor()
                try:
                    cursor.execute('DELETE FROM %s' % endpoint.table(spec['table']))
                finally:
                    endpoint.release(cursor)
            written = insert(endpoint, spec['table'], columns, rows) if rows else 0
        except Exception as error:  # noqa: BLE001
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


def transform(app, user_id, definition: Mapping[str, Any], limit: int) -> dict[str, Any]:
    """Read the source (and the tables of joins and unions), run the steps, fit the output to the target. Reads only."""
    engine, columns, rows, truncated = read_table(app, user_id, definition['source'], limit)
    if truncated:
        raise etl.PipelineRefused('%s holds more than %d rows, more than a run takes. Filter at the source or split the pipeline.' % (definition['source']['table'], limit))
    tables = {}

    def load(spec):
        key = (spec['table'], spec['label'], str(sorted((spec['side'] or {}).items(), key=str)))
        if key not in tables:
            _e, c, r, cut = read_table(app, user_id, spec, limit)
            if cut:
                raise etl.PipelineRefused('%s holds more than %d rows, more than a run takes.' % (spec['table'], limit))
            tables[key] = (c, r)
        return tables[key]
    done = etl.apply_steps(columns, rows, definition['steps'], load, definition['on_error'])
    t_engine, t_columns = target_columns(app, user_id, definition['target'])
    fit = etl.fit_target(done['columns'], done['rows'], t_columns, definition['on_error'])
    sources = [{'database': definition['source']['label'], 'table': definition['source']['table']}] + [
        {'database': s['with_']['label'], 'table': s['with_']['table']} for s in definition['steps'] if s['op'] in ('join', 'union')]
    return {'read': len(rows), 'output': done, 'fit': fit, 'target_engine': t_engine, 'source_engine': engine, 'sources': sources, 'partial': False}


def run_definition(app, owner: int, store, pipeline_id: str, version: int, definition: Mapping[str, Any], trigger: str) -> dict[str, Any]:
    """Run one saved pipeline: every refusal that can be known comes before the run is recorded, then the run is recorded and written. Used by a person's run and by a schedule."""
    label = definition['target']['label']
    started = time.monotonic()
    got = transform(app, owner, definition, etl.MAX_ROWS)                  # every refusal that can be known comes before the run is recorded
    fit = got['fit']
    if fit['missing_required']:
        raise etl.PipelineRefused('The target column %s cannot be empty and the pipeline does not fill it.' % fit['missing_required'][0])
    lineage = {'sources': got['sources'], 'target': {'database': label, 'table': definition['target']['table']}, 'mode': definition['target']['mode']}
    run_id = store.start_run(owner, pipeline_id, version, etl.idempotent(definition), lineage)
    rejected = got['output']['rejected_count'] + fit['rejected_count']
    state, written, detail = 'failed', None, {'rejected': (got['output']['rejected'] + fit['rejected'])[:etl.SHOWN]}
    if trigger != 'manual':
        detail['trigger'] = trigger
    try:
        if not fit['rows'] and definition['target']['mode'] == 'append':
            state, written = 'done', 0
        else:
            result = write_target(app, owner, definition['target'], got['target_engine'], fit['columns'], fit['rows'], definition['target']['mode'])
            state = {'ok': 'done', 'failed': 'failed', 'unknown': 'unknown'}[result['outcome']]
            written, detail['error'] = result['written'], result['error']
    except etl.PipelineRefused as error:
        detail['error'] = {'message': str(error)}
    except Exception as error:  # noqa: BLE001 - recorded by class only
        state, detail['error'] = 'unknown', {'error_type': type(error).__name__}
    store.finish_run(owner, run_id, state, got['read'], written, rejected, detail)
    from . import dd_attention
    dd_attention.sync_pipeline_run(app, owner, pipeline_id, definition.get('name'), state)
    from pgadmin.cdeadmin.workspace import activity_hooks
    activity_hooks.pipeline_finished(owner, {'done': 'ok', 'failed': 'failed', 'unknown': 'unknown'}[state], duration_ms=int((time.monotonic() - started) * 1000))
    note = {'done': 'The rows were written in one transaction.' if written else 'There was nothing to write.',
            'failed': 'The run failed. Nothing was written.',
            'unknown': 'The outcome is unknown. Studio has not retried and will not, and will not start this pipeline again until you have looked at the target and settled the run.'}[state]
    return {'run': run_id, 'state': state, 'rows_read': got['read'], 'rows_written': written, 'rows_rejected': rejected, 'idempotent': etl.idempotent(definition),
            'lineage': lineage, 'detail': detail, 'note': note + ('' if etl.idempotent(definition) else ' This pipeline appends, so running it again adds the rows again.')}


def init_app(app) -> None:
    from flask import Blueprint, jsonify, request
    from flask_security import current_user
    from pgadmin.user_login_check import pga_login_required

    if 'cdeadmin_etl' in app.blueprints:
        return
    api = Blueprint('cdeadmin_etl', __name__)
    base = '/cdeadmin/data_developer/etl'

    def holds(permission):
        check = getattr(current_user, 'has_permission', None)
        try:
            return bool(check(permission)) if callable(check) else False
        except Exception:  # noqa: BLE001
            return False

    def fail(message, status=400):
        return jsonify(success=0, errormsg=str(message)), status

    def body():
        data = request.get_json(silent=True)
        return data if isinstance(data, dict) else {}

    def guarded(action):
        try:
            return jsonify(success=1, data=action(body(), int(current_user.id), etl_store.shared_store()))
        except (etl.PipelineRefused, etl_store.StoreRefused) as error:
            return fail(error)

    def definition_of(data, owner, store):
        if data.get('id'):
            found = store.pipeline(owner, str(data['id']))
            if found is None:
                raise etl.PipelineRefused('That pipeline was not found.')
            return found['id'], found['version'], found['definition']
        return None, 0, etl.validate(data.get('definition'))

    @api.route(base + '/pipelines', methods=['POST'])
    @pga_login_required
    def pipelines():
        def work(_data, owner, store):
            store.settle_stale(owner)
            return {'items': store.pipelines(owner), 'can_run': holds(RUN)}
        return guarded(work)

    @api.route(base + '/get', methods=['POST'])
    @pga_login_required
    def get():
        def work(data, owner, store):
            found = store.pipeline(owner, str(data.get('id') or ''))
            if found is None:
                raise etl.PipelineRefused('That pipeline was not found.')
            return found
        return guarded(work)

    @api.route(base + '/save', methods=['POST'])
    @pga_login_required
    def save():
        return guarded(lambda data, owner, store: store.save(owner, etl.validate(data.get('definition')), str(data['id']) if data.get('id') else None))

    @api.route(base + '/delete', methods=['POST'])
    @pga_login_required
    def delete():
        return guarded(lambda data, owner, store: {'deleted': store.delete(owner, str(data.get('id') or ''))})

    @api.route(base + '/runs', methods=['POST'])
    @pga_login_required
    def runs():
        def work(data, owner, store):
            store.settle_stale(owner)
            return {'items': store.runs(owner, str(data.get('id') or ''))}
        return guarded(work)

    @api.route(base + '/settle', methods=['POST'])
    @pga_login_required
    def settle():
        def work(data, owner, store):
            if not holds(RUN):
                raise etl.PipelineRefused('You do not have the permission this needs (%s).' % RUN)
            run = str(data.get('run') or '')
            pipeline = store.pipeline_of_run(owner, run)
            settled = store.acknowledge_unknown(owner, run, str(getattr(current_user, 'username', '') or ''))
            if settled and pipeline:
                from . import dd_attention
                dd_attention.sync_pipeline_run(app, owner, pipeline, None, 'settled')
            return {'settled': settled}
        return guarded(work)

    @api.route(base + '/preview', methods=['POST'])
    @pga_login_required
    def preview():
        """Read up to 1,000 rows, run the steps and fit the output to the target, writing nothing."""
        def work(data, owner, store):
            _id, _version, definition = definition_of(data, owner, store)
            definition = {**definition, 'on_error': 'skip'}                        # a preview shows every rejection instead of stopping at the first
            got = transform(app, owner, definition, PREVIEW_ROWS)
            out, fit = got['output'], got['fit']
            return {'columns': fit['columns'], 'rows': [[None if v is None else str(v) for v in r] for r in fit['rows'][:20]], 'rows_read': got['read'], 'rows_out': len(fit['rows']),
                    'counts': out['counts'], 'rejected': (out['rejected'] + fit['rejected'])[:etl.SHOWN], 'rejected_count': out['rejected_count'] + fit['rejected_count'],
                    'missing_required': fit['missing_required'], 'idempotent': etl.idempotent(definition), 'mode': definition['target']['mode'],
                    'note': 'A preview reads at most %d rows of each table and writes nothing.' % PREVIEW_ROWS}
        return guarded(work)

    @api.route(base + '/run', methods=['POST'])
    @pga_login_required
    def run():
        def work(data, owner, store):
            if not holds(RUN):
                raise etl.PipelineRefused('You do not have the permission this needs (%s).' % RUN)
            pipeline_id, version, definition = definition_of(data, owner, store)
            if not pipeline_id:
                raise etl.PipelineRefused('Save the pipeline before running it, so the run has a record to belong to.')
            label = definition['target']['label']
            if str(data.get('typed') or '') != label:
                raise etl.PipelineRefused('Type the name of the target database exactly to confirm: %s.' % label)
            if definition['target']['mode'] == 'replace' and data.get('confirm_replace') is not True:
                raise etl.PipelineRefused('This pipeline replaces every row of %s. Confirm that to run it.' % definition['target']['table'])
            return run_definition(app, owner, store, pipeline_id, version, definition, 'manual')
        return guarded(work)

    app.register_blueprint(api)
