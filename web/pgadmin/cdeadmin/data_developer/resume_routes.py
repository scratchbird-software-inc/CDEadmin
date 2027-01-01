##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Routes of resumable transfers (docs/DATA_DEVELOPER.md DD-IO-04): ``/cdeadmin/data_developer/move/resumable/...``. Each call to ``step`` works for a bounded time and returns the progress."""

from __future__ import annotations

import time
from typing import Any

from . import move_resume as mr, move_transfer as mt, transfer_store as ts

TRANSFER = 'dd.move.transfer'


def _spec(data: dict) -> dict:
    keep = {'source': data.get('source') or {}, 'target': data.get('target') or {}, 'tables': data.get('tables'), 'types': data.get('types') if isinstance(data.get('types'), dict) else {}}
    return {**keep, 'label': str(data.get('label') or '')}


def create_tables(target, t_engine: str, plans: list) -> tuple[list, list]:
    """Create the tables the plan says are new and commit them. Returns ``(created, not_dropped)``; raises with what was created already removed where the engine allows."""
    from .copier import _failure
    created: list[str] = []
    try:
        for plan in plans:
            if plan['mode'] == 'create':
                cursor = target.cursor()
                try:
                    cursor.execute(mt.create_sql(target, plan))
                finally:
                    target.release(cursor)
                created.append(plan['table'])
        target.end('commit')
        return created, []
    except Exception as error:  # noqa: BLE001
        failure = _failure(error)
        try:
            target.end('rollback')
        except Exception:  # noqa: BLE001
            pass
        left = []
        if t_engine not in mt.TRANSACTIONAL_DDL:
            for name in created:
                try:
                    cursor = target.cursor()
                    try:
                        cursor.execute('DROP TABLE %s' % target.table(name))
                    finally:
                        target.release(cursor)
                    target.end('commit')
                except Exception:  # noqa: BLE001
                    left.append(name)
        raise mr.ResumeRefused('The tables could not be created (%s). %s' % (failure.get('error_type', 'error'), ('These were created and could not be removed: %s.' % ', '.join(left)) if left else 'Nothing was kept.')) from None


def add(api, base, open_transfer, app, holds, fail, jsonify, request, current_user, transfer_view) -> None:
    from pgadmin.user_login_check import pga_login_required

    def need():
        if not holds(TRANSFER):
            return fail('You do not have the permission this needs (%s).' % TRANSFER, 403)
        return None

    def body():
        data = request.get_json(silent=True)
        return data if isinstance(data, dict) else {}

    def shown(job):
        return {'id': job['id'], 'label': job['label'], 'created_at': job['created_at'], 'updated_at': job['updated_at'], **mr.progress(job['state']), 'chunk': job['state']['chunk'],
                'busy': job['busy_until'] > time.time()}

    def find(owner, data):
        job = ts.shared_store().get(owner, str(data.get('id') or ''))
        if job is None:
            raise mr.ResumeRefused('That transfer is not one of yours, or no longer exists.')
        if job['status'] == 'abandoned':
            raise mr.ResumeRefused('That transfer was abandoned.')
        return job

    @api.route(base + '/resumable/start', methods=['POST'])
    @pga_login_required
    def start():
        """Check the plan and the keys, create the new tables, and record the transfer. No row is copied yet; ``step`` copies."""
        refused = need()
        if refused:
            return refused
        data, owner = body(), int(current_user.id)
        try:
            label = str(data.get('label') or '')
            if not label or str(data.get('typed') or '') != label:
                raise mr.ResumeRefused('Type the name of the target database exactly to confirm: %s.' % label)
            keys = data.get('keys') if isinstance(data.get('keys'), dict) else {}
            with open_transfer(app, owner, data, True) as (s_engine, t_engine, source, target, plans, total):
                view = transfer_view(plans, total, s_engine, t_engine)
                if view['needs_type']:
                    raise mr.ResumeRefused('Choose a type for %s before running.' % view['needs_type'][0])
                if not total:
                    raise mr.ResumeRefused('The tables hold no rows.')
                chosen, totals, before = {}, {}, {}
                from .copier import _count
                for plan in plans:
                    columns = [{'name': c['name'], 'type': c['source_type']} for c in plan['columns']]
                    chosen[plan['table']] = mr.check_key(source, plan['table'], columns, keys.get(plan['table']))
                    totals[plan['table']] = _count(source, plan['table'])
                    before[plan['table']] = 0 if plan['mode'] == 'create' else _count(target, plan['table'])
                source.end('rollback')
                state = mr.new_state(plans, chosen, totals, before, int(data.get('chunk') or mr.CHUNK_DEFAULT))
                state['created'], _left = create_tables(target, t_engine, plans)
                job = ts.shared_store().create(owner, label, {**_spec(data), 'append': True}, state)
        except (mr.ResumeRefused, mt.TransferRefused) as error:
            return fail(error)
        return jsonify(success=1, data={'id': job, **mr.progress(state), 'lossy': view['lossy'], 'not_carried': view['not_carried'], 'created': state['created'],
                                        'note': 'The transfer is ready. Nothing has been copied yet: carry on to copy it in chunks.'})

    @api.route(base + '/resumable/step', methods=['POST'])
    @pga_login_required
    def step():
        """Copy chunks for a bounded time and say how far it has got. Calling it again carries on from the last committed chunk."""
        refused = need()
        if refused:
            return refused
        data, owner, store = body(), int(current_user.id), ts.shared_store()
        try:
            job = find(owner, data)
            if mr.status_of(job['state']) in ('done', 'unknown'):
                return jsonify(success=1, data={**shown(job), 'note': 'Nothing was run: the transfer is %s.' % mr.status_of(job['state'])})
            try:
                store.claim(owner, job['id'])
            except ts.Busy:
                raise mr.ResumeRefused('Another call is already working on this transfer.') from None
            before = mr.status_of(job['state'])
            started = time.monotonic()
            try:
                spec = {**job['spec'], 'append': True}
                with open_transfer(app, owner, spec, True) as (s_engine, t_engine, source, target, _plans, _total):
                    state = job['state']
                    mr.step(source, target, s_engine, t_engine, state, lambda st: store.save(owner, job['id'], st, mr.status_of(st)), mr.BUDGET_DEFAULT if data.get('budget') is None else float(data['budget']))
            finally:
                store.save(owner, job['id'], job['state'], mr.status_of(job['state']), release=True)
            after = mr.status_of(job['state'])
        except (mr.ResumeRefused, mt.TransferRefused) as error:
            return fail(error)
        if after in ('done', 'unknown') and before != after:
            from pgadmin.cdeadmin.workspace import activity_hooks
            activity_hooks.transfer_finished(owner, 'ok' if after == 'done' else 'unknown', duration_ms=int((time.monotonic() - started) * 1000))
        job = store.get(owner, job['id'])
        note = {'done': 'Every table was copied and the counts match.', 'in_progress': 'Carry on to copy more.', 'failed': 'A chunk failed and was rolled back; nothing of it was written. Carry on to try again.',
                'unknown': 'A chunk has an unknown outcome. Studio has not retried and will not: look at the evidence and settle it.'}[after]
        return jsonify(success=1, data={**shown(job), 'note': note})

    @api.route(base + '/resumable/jobs', methods=['POST'])
    @pga_login_required
    def jobs():
        data, owner, store = body(), int(current_user.id), ts.shared_store()
        try:
            if data.get('id'):
                return jsonify(success=1, data=shown(find(owner, data)))
            return jsonify(success=1, data={'items': [{**j, 'status': j['status']} for j in store.jobs(owner)]})
        except mr.ResumeRefused as error:
            return fail(error)

    @api.route(base + '/resumable/settle', methods=['POST'])
    @pga_login_required
    def settle():
        """Show what the target holds against the two possibilities for an unknown chunk and, if ``decision`` is given and the count agrees, settle it."""
        refused = need()
        if refused:
            return refused
        data, owner, store = body(), int(current_user.id), ts.shared_store()
        try:
            job = find(owner, data)
            try:
                store.claim(owner, job['id'])
            except ts.Busy:
                raise mr.ResumeRefused('Another call is already working on this transfer.') from None
            try:
                with open_transfer(app, owner, {**job['spec'], 'append': True}, False) as (_s, _t, _source, target, _plans, _total):
                    found = mr.settle(target, job['state'], str(data.get('table') or ''), data.get('decision'))
                    target.end('rollback')
            finally:
                store.save(owner, job['id'], job['state'], mr.status_of(job['state']), release=True)
        except (mr.ResumeRefused, mt.TransferRefused) as error:
            return fail(error)
        return jsonify(success=1, data={'evidence': found, **shown(store.get(owner, job['id']))})

    @api.route(base + '/resumable/abandon', methods=['POST'])
    @pga_login_required
    def abandon():
        refused = need()
        if refused:
            return refused
        data, owner, store = body(), int(current_user.id), ts.shared_store()
        try:
            job = find(owner, data)
            if job['busy_until'] > time.time():
                raise mr.ResumeRefused('A call is working on this transfer. Wait for it to end.')
            store.set_status(owner, job['id'], 'abandoned')
        except mr.ResumeRefused as error:
            return fail(error)
        return jsonify(success=1, data={'id': job['id'], 'note': 'The transfer was abandoned. The tables it created and the rows it wrote are still in the target database; Studio removed nothing.'})
