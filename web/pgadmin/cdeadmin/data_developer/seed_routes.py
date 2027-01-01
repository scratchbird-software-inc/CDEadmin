##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Routes for seed and reference data as files (docs/DATA_DEVELOPER.md DD-GIT-09), added to the Source control blueprint: ``/cdeadmin/data_developer/source/seed/...``.

Writing the files needs ``dd.source.write`` (as writing structure does); applying them to a database needs ``dd.move.write`` (as an import does), the database's name typed and, for ``sync``
where rows would be deleted, a confirmation. Planning reads only.
"""

from __future__ import annotations

import time
from typing import Any, Mapping

from . import seed as sd, source_control as sc
from .etl_routes import read_table, target_columns

APPLY = 'dd.move.write'
TARGET_ROWS = 100_000


def write_plans(app, user_id, side: Mapping[str, Any], engine: str, plans: list) -> dict[str, Any]:
    """Apply every table's plan on the target in one transaction: ``{'outcome': ok|failed|unknown, 'counts', 'error'}``. Replaced in tests."""
    from .copier import _failure
    from .host import MaskedCopyRefused, open_side, require_transactional
    from .routes import _resolver
    try:
        provider, route, found, schema = _resolver(app, user_id)(side, True)
        if found != engine:
            raise sd.SeedRefused('The database changed engine since the plan.')
        opened = open_side(provider, route, found, schema, writing=True)
        endpoint = opened.__enter__()
    except MaskedCopyRefused as error:
        raise sd.SeedRefused(str(error)) from None
    except sd.SeedRefused:
        raise
    except Exception:  # noqa: BLE001
        raise sd.SeedRefused('The target could not be opened for writing. Nothing was written.') from None
    from decimal import Decimal
    plain = type(endpoint.connection).__module__.startswith('sqlite3')                       # sqlite3 binds no Decimal

    def bind(v):
        return str(v) if plain and isinstance(v, Decimal) else v
    try:
        try:
            require_transactional(endpoint, found, [p['table'] for p in plans])
        except MaskedCopyRefused as error:
            raise sd.SeedRefused(str(error)) from None
        counts = []
        try:
            cursor = endpoint.cursor()
            try:
                for p in plans:
                    q = p['plan']
                    real, table = q['real'], endpoint.table(p['table'])
                    where = lambda keys: ' AND '.join('%s = %s' % (endpoint.name(real[k]), endpoint.placeholders(1)) for k in keys)  # noqa: E731
                    for k in q['delete']:
                        cursor.execute('DELETE FROM %s WHERE %s' % (table, where(q['key'])), tuple(bind(k[c]) for c in q['key']))
                    for u in q['update']:
                        names = list(u['set'])
                        cursor.execute('UPDATE %s SET %s WHERE %s' % (table, ', '.join('%s = %s' % (endpoint.name(real[n]), endpoint.placeholders(1)) for n in names), where(q['key'])),
                                       tuple([bind(u['set'][n]) for n in names] + [bind(u['key'][c]) for c in q['key']]))
                    for r in q['insert']:
                        cursor.execute('INSERT INTO %s (%s) VALUES (%s)' % (table, ', '.join(endpoint.name(real[c]) for c in q['columns']), endpoint.placeholders(len(q['columns']))),
                                       tuple(bind(r[c]) for c in q['columns']))
                    counts.append({'table': p['table'], 'inserted': len(q['insert']), 'updated': len(q['update']), 'deleted': len(q['delete'])})
            finally:
                endpoint.release(cursor)
        except Exception as error:  # noqa: BLE001
            try:
                endpoint.end('rollback')
            except Exception:  # noqa: BLE001
                return {'outcome': 'unknown', 'counts': [], 'error': {'error_type': 'RollbackNotConfirmed'}}
            return {'outcome': 'failed', 'counts': [], 'error': {**_failure(error), 'message': str(error)[:300]}}
        try:
            endpoint.end('commit')
        except Exception:  # noqa: BLE001 - a commit that did not answer may have happened
            return {'outcome': 'unknown', 'counts': [], 'error': {'error_type': 'CommitNotConfirmed'}}
        return {'outcome': 'ok', 'counts': counts, 'error': None}
    finally:
        try:
            opened.__exit__(None, None, None)
        except Exception:  # noqa: BLE001
            pass


def add(api, base, serve, app, uid, holds, fail, username) -> None:
    from pgadmin.user_login_check import pga_login_required

    def spec(data, table, schema=None):
        return {'side': data.get('side') or {}, 'label': str(data.get('label') or ''), 'table': table}

    @api.route(base + '/seed/export', methods=['POST'])
    @pga_login_required
    def seed_export():
        """Write chosen tables' rows into the repository's ``seed`` folder, sorted by key, and commit when asked. All tables are read before any file is written."""
        def work(repo, data):
            wanted = data.get('tables')
            if not isinstance(wanted, list) or not wanted or len(wanted) > 50:
                raise sd.SeedRefused('Choose one to fifty tables.')
            entries = [sd.validate_entry(t) for t in wanted]
            if len({(e['schema'], e['table']) for e in entries}) != len(entries):
                raise sd.SeedRefused('Choose each table once.')
            prepared = []
            for e in entries:
                _eng, columns, rows, truncated = read_table(app, uid(), spec(data, e['table']), sd.MAX_ROWS)
                if truncated:
                    raise sd.SeedRefused('%s holds more than %d rows, more than seed data takes. Seed data is small reference data.' % (e['table'], sd.MAX_ROWS))
                _e2, table_columns = target_columns(app, uid(), spec(data, e['table']))
                names = e['columns'] or [c['name'] for c in table_columns]
                for n in names + e['key']:
                    if n not in columns:
                        raise sd.SeedRefused('%s has no column %s.' % (e['table'], n))
                if any(k not in names for k in e['key']):
                    raise sd.SeedRefused('The key columns must be among the columns kept.')
                typed = [{'name': c['name'], 'type': str(c['type'])} for c in table_columns if c['name'] in names]
                index = [columns.index(n) for n in [c['name'] for c in typed]]
                prepared.append((e, typed, sd.build_rows([c['name'] for c in typed], [[r[i] for i in index] for r in rows], e['key'])))
            written = [{'table': e['table'], **sd.write(repo, e, typed, rows)} for e, typed, rows in prepared]
            answer: dict[str, Any] = {'written': written}
            if data.get('commit') is True:
                answer['commit'] = sc.commit(repo, str(data.get('message') or 'Seed data'), username(), sd.SEED)
            return {**answer, **sc.status(repo)}
        return serve(work, write=True)

    @api.route(base + '/seed/list', methods=['POST'])
    @pga_login_required
    def seed_list():
        def work(repo, data):
            manifest, files = sd.read_state(repo, data.get('state'))
            items = []
            for t in manifest['tables']:
                item = {'table': t['table'], 'schema': t.get('schema'), 'path': t['path'], 'key': t['key'], 'columns': [c['name'] for c in t['columns']], 'rows': None, 'problem': None}
                try:
                    item['rows'] = len(sd.parse_rows(t, files.get(t['path'])))
                except sd.SeedRefused as error:
                    item['problem'] = str(error)
                items.append(item)
            return {'items': items}
        return serve(work)

    def plans_for(repo, data, writing):
        manifest, files = sd.read_state(repo, data.get('state'))
        chosen = data.get('paths')
        entries = [t for t in manifest['tables'] if not chosen or t['path'] in chosen]
        if not entries or (chosen and len(entries) != len(set(chosen))):
            raise sd.SeedRefused('Choose seed tables that exist in this state.')
        mode = str(data.get('mode') or 'upsert')
        out, engine = [], None
        for t in entries:
            rows = sd.parse_rows(t, files.get(t['path']))
            engine, names, live, truncated = read_table(app, uid(), spec(data, t['table']), TARGET_ROWS)
            if truncated:
                raise sd.SeedRefused('%s holds more than %d rows, more than a seed comparison reads.' % (t['table'], TARGET_ROWS))
            _e, table_columns = target_columns(app, uid(), spec(data, t['table']))
            out.append({'table': t['table'], 'path': t['path'], 'plan': sd.plan(t, rows, table_columns, names, live, mode)})
        return engine, out

    @api.route(base + '/seed/plan', methods=['POST'])
    @pga_login_required
    def seed_plan():
        """What applying the seed files would do to a connected database, table by table. Reads only; nothing is written."""
        def work(repo, data):
            engine, plans = plans_for(repo, data, False)
            return {'engine': engine, 'mode': str(data.get('mode') or 'upsert'), 'tables': [{'table': p['table'], 'path': p['path'], **sd.summary(p['plan'])} for p in plans]}
        return serve(work)

    @api.route(base + '/seed/apply', methods=['POST'])
    @pga_login_required
    def seed_apply():
        """Apply the seed files to a connected database in one transaction, after the plan is made again and everything that can stop it has been checked."""
        if not holds(APPLY):
            return fail('You do not have the permission this needs (%s).' % APPLY, 403)

        def work(repo, data):
            started = time.time()
            label = str(data.get('label') or '')
            if not label or str(data.get('typed') or '') != label:
                raise sd.SeedRefused('Type the name of the target database exactly to confirm: %s.' % (label or 'it'))
            engine, plans = plans_for(repo, data, True)
            for p in plans:
                q = p['plan']
                if q['rejected_count']:
                    raise sd.SeedRefused('%s: %d row(s) of the file do not fit the table (for example %s). Fix the file.' % (p['table'], q['rejected_count'], q['rejected'][0]['reason']))
                if q['missing_required']:
                    raise sd.SeedRefused('%s: the column %s cannot be empty and the seed file does not hold it.' % (p['table'], q['missing_required'][0]))
            deletes = sum(len(p['plan']['delete']) for p in plans)
            if deletes and data.get('confirm_delete') is not True:
                raise sd.SeedRefused('Syncing would delete %d row(s) that are not in the files. Confirm the deletion to go on.' % deletes)
            if not any(p['plan']['insert'] or p['plan']['update'] or p['plan']['delete'] for p in plans):
                return {'outcome': 'ok', 'counts': [], 'note': 'The database already holds what the files hold. Nothing was written.'}
            done = write_plans(app, uid(), data.get('side') or {}, engine, plans)
            from pgadmin.cdeadmin.workspace import activity_hooks
            activity_hooks.import_finished(uid(), done['outcome'], duration_ms=int((time.time() - started) * 1000))
            note = {'ok': 'The changes were written in one transaction.', 'failed': 'The run failed. Nothing was written.',
                    'unknown': 'The outcome is unknown. Studio has not retried and will not. Look at the tables before applying again.'}[done['outcome']]
            return {**done, 'note': note}
        return serve(work)
