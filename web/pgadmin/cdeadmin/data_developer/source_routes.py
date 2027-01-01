##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Routes of the Source control surface (docs/DATA_DEVELOPER.md DD-GIT-01, 06): ``/cdeadmin/data_developer/source/...``.

Repositories are kept by Studio in a folder of its own, one folder per signed-in user, so a person's structure files (which describe their databases) are not
another person's. Reading needs only the sign-in; export, commit, branch, switch and tag need ``dd.source.write`` (a proposed key). Exporting reads the database's
catalog behind the same checks as Schema Comparison. Nothing here pushes or pulls (DD-GIT-07).
"""

from __future__ import annotations

import os
from pathlib import Path

from . import source_control as sc

WRITE = 'dd.source.write'
REMOTE = 'dd.git.remote'
DEPLOY = 'dd.deploy.production'


def repositories_root(user_id) -> Path:
    explicit = os.environ.get('CDEADMIN_STRUCTURE_REPOSITORIES')
    if explicit:
        base = Path(explicit)
    else:
        from pgadmin.cdeadmin.design_store.service import default_store_path
        base = Path(default_store_path()).parent / 'structure_repositories'
    return base / ('user-%s' % int(user_id))


def capture_snapshot(app, user_id, side):
    """The snapshot of one connected database: ``(engine, value)``. Replaced in tests."""
    from .routes import _capture
    from .schema_compare import SchemaCompare
    done = SchemaCompare(_capture(app, user_id)).capture(side)
    return done['value']['engine'], done['value'], done.get('warnings') or []


def run_on_target(app, user_id, side, engine, steps):
    """Open the target for writing and run the steps. A connection that cannot be opened ran nothing, and says so. Replaced in tests."""
    from . import deploy
    from .host import MaskedCopyRefused, open_side
    from .routes import _resolver
    try:
        provider, route, found, schema = _resolver(app, user_id)(side, True)
        opened = open_side(provider, route, found, schema or ('public' if found == 'postgresql' else None), writing=True)
        endpoint = opened.__enter__()
    except MaskedCopyRefused as error:
        raise deploy.DeployRefused(str(error)) from None
    except Exception:  # noqa: BLE001 - never what the driver said: it can name hosts, users and files
        raise deploy.DeployRefused('The target could not be opened for writing. Nothing was run.') from None
    try:
        return deploy.execute(endpoint, steps, engine in deploy.TRANSACTIONAL)
    finally:
        try:
            opened.__exit__(None, None, None)
        except Exception:  # noqa: BLE001
            pass


def target_state(app, user_id, side, writing):
    """A context manager yielding ``(engine, endpoint, record or None)`` for one connected database: its migration record (None when it has no record table). Replaced in tests."""
    from contextlib import contextmanager
    from . import migration_record as mr
    from .host import MaskedCopyRefused, catalog, open_side
    from .routes import _resolver

    @contextmanager
    def opened():
        try:
            provider, route, engine, schema = _resolver(app, user_id)(side, writing)
            with open_side(provider, route, engine, schema or ('public' if engine == 'postgresql' else None), writing=writing) as endpoint:
                present = any(t['table'].lower() == mr.TABLE for t in catalog(endpoint, engine, schema))
                record = mr.read_record(endpoint) if present else None
                if not writing:
                    endpoint.end('rollback')
                yield engine, endpoint, record
        except MaskedCopyRefused as error:
            raise mr.MigrationRefused(str(error)) from None
        except mr.MigrationRefused:
            raise
        except Exception:  # noqa: BLE001 - never what the driver said: it can name hosts, users and files
            raise mr.MigrationRefused('The database could not be read. Check that it is connected and that the account may read it.') from None
    return opened()


def init_app(app) -> None:
    from flask import Blueprint, jsonify, request
    from flask_security import current_user
    from pgadmin.user_login_check import pga_login_required

    from .schema_compare import SchemaCompareRefused

    if 'cdeadmin_source_control' in app.blueprints:
        return
    api = Blueprint('cdeadmin_source_control', __name__)
    base = '/cdeadmin/data_developer/source'

    def body():
        data = request.get_json(silent=True)
        return data if isinstance(data, dict) else {}

    def holds(permission):
        check = getattr(current_user, 'has_permission', None)
        try:
            return bool(check(permission)) if callable(check) else False
        except Exception:  # noqa: BLE001
            return False

    def uid():
        return int(current_user.id)

    def fail(message, status=400):
        return jsonify(success=0, errormsg=str(message)), status

    def credential_for(repo):
        """The signed-in person's saved credential for the remote's host, decrypted for one command (the same store the Analytics Git settings use), or None."""
        from pgadmin.cdeadmin.bi_jobs import git_store
        from pgadmin.cdeadmin.bi_jobs.errors import BIJobError
        from pgadmin.cdeadmin.bi_jobs.service import BIJobService
        from pgadmin.model import db
        remote = sc._remote_of(repo)
        try:
            return BIJobService(db.session)._credential(uid(), remote)
        except BIJobError as error:
            raise sc.SourceControlRefused(str(error)) from None

    def serve(action, *, write=False, create=False, remote=False):
        if write and not holds(WRITE):
            return fail('You do not have the permission this needs (%s).' % WRITE, 403)
        if remote and not holds(REMOTE):
            return fail('You do not have the permission this needs (%s).' % REMOTE, 403)
        data = body()
        try:
            repo = sc.repository(repositories_root(uid()), data.get('repository') or request.args.get('repository') or '', create=create and holds(WRITE))
            return jsonify(success=1, data=action(repo, data))
        except (sc.SourceControlRefused, SchemaCompareRefused) as error:
            return fail(error)

    @api.route(base + '/repositories', methods=['GET'])
    @pga_login_required
    def listing():
        return jsonify(success=1, data={'repositories': sc.repositories(repositories_root(uid())), 'can_write': holds(WRITE)})

    @api.route(base + '/create', methods=['POST'])
    @pga_login_required
    def create():
        return serve(lambda repo, _d: {'repository': repo.name, **sc.status(repo)}, write=True, create=True)

    @api.route(base + '/status', methods=['POST'])
    @pga_login_required
    def status():
        return serve(lambda repo, _d: {**sc.status(repo), **sc.branches(repo), 'tags': sc.tags(repo), 'migrations': sc.migrations(repo), 'remote': sc.get_remote(repo), 'merging': sc.merge_in_progress(repo),
                                                         'conflicts': sc.conflicts(repo) if sc.merge_in_progress(repo) else [], 'can_remote': holds(REMOTE), 'deploy_allowed': holds(DEPLOY), 'seed_apply_allowed': holds('dd.move.write')})

    @api.route(base + '/export', methods=['POST'])
    @pga_login_required
    def export():
        """Write the live structure of a connected database into the repository's ``structure`` folder, and commit it when asked (DD-GIT-01)."""
        def work(repo, data):
            engine, value, warnings = capture_snapshot(app, uid(), data.get('side') or {})
            built = sc.layout(engine, value)
            written = sc.write_structure(repo, built)
            answer = {'engine': engine, 'revision': value.get('revision'), 'files': written, 'not_written': built['skipped'][:500], 'not_written_total': len(built['skipped']),
                      'warnings': warnings}
            if data.get('commit') is True:
                answer['commit'] = sc.commit(repo, str(data.get('message') or 'Structure of %s' % (data.get('label') or engine)), str(getattr(current_user, 'username', '') or ''))
            return {**answer, **sc.status(repo)}
        return serve(work, write=True)

    @api.route(base + '/compare', methods=['POST'])
    @pga_login_required
    def compare():
        """The repository's structure files against a connected database as it is now (DD-CMP-01 live to files; DD-GIT-05 drift from the files). Reads only; nothing is
        written to the repository or the database. ``commit`` compares the files as they were at a commit, ``path`` adds the difference of one object."""
        def work(repo, data):
            engine, value, warnings = capture_snapshot(app, uid(), data.get('side') or {})
            built = sc.layout(engine, value)
            files = sc.read_files(repo, data.get('commit') or None)
            if not files:
                raise sc.SourceControlRefused('The repository has no structure files%s. Write them first.' % (' at that commit' if data.get('commit') else ''))
            answer = {**sc.compare(files, built), 'engine': engine, 'revision': value.get('revision'), 'warnings': warnings}
            path = data.get('path')
            if path:
                live = next((f for f in built['files'] if f['path'] == path), None)
                answer['difference'] = sc.object_diff(files.get(path, ''), live['content'] if live else '', path)
            return answer
        return serve(work)

    @api.route(base + '/remote', methods=['POST'])
    @pga_login_required
    def remote():
        return serve(lambda repo, d: sc.set_remote(repo, d.get('url')), remote=True)

    @api.route(base + '/pull', methods=['POST'])
    @pga_login_required
    def pull():
        return serve(lambda repo, _d: sc.pull(repo, credential_for(repo), str(getattr(current_user, 'username', '') or '')), remote=True)

    @api.route(base + '/push', methods=['POST'])
    @pga_login_required
    def push():
        return serve(lambda repo, _d: sc.push(repo, credential_for(repo)), remote=True)

    @api.route(base + '/resolve', methods=['POST'])
    @pga_login_required
    def resolve():
        return serve(lambda repo, d: sc.resolve(repo, str(d.get('path') or ''), str(d.get('choice') or ''), d.get('text')), remote=True)

    @api.route(base + '/finish_merge', methods=['POST'])
    @pga_login_required
    def finish_merge():
        return serve(lambda repo, _d: {**sc.finish_merge(repo, str(getattr(current_user, 'username', '') or '')), **sc.status(repo)}, remote=True)

    @api.route(base + '/abort_merge', methods=['POST'])
    @pga_login_required
    def abort_merge():
        return serve(lambda repo, _d: sc.abort_merge(repo), remote=True)

    @api.route(base + '/migration', methods=['POST'])
    @pga_login_required
    def migration():
        """Preview (``write`` false) or write the next numbered migration: the steps that would bring a connected database to the repository's structure files (DD-GIT-03).
        Nothing is run against the database; the script is for a person to read and run."""
        def work(repo, data):
            engine, value, warnings = capture_snapshot(app, uid(), data.get('side') or {})
            built = sc.layout(engine, value)
            files = sc.read_files(repo, data.get('at') or None)
            if not files:
                raise sc.SourceControlRefused('The repository has no structure files. Write them first.')
            made = sc.plan(engine, files, built, data.get('renames') or [])
            answer = {**made, 'engine': engine, 'warnings': warnings, 'revision': value.get('revision')}
            if data.get('write') is True:
                if not made['steps']:
                    raise sc.SourceControlRefused('The database already matches the files; there is nothing to migrate.')
                if not holds(WRITE):
                    raise sc.SourceControlRefused('You do not have the permission this needs (%s).' % WRITE)
                text = sc.script(engine, str(data.get('name') or ''), made)
                answer['path'] = sc.write_migration(repo, str(data.get('name') or ''), text)
                if data.get('commit') is True:
                    answer['commit'] = sc.commit(repo, 'Migration %s' % answer['path'].split('/')[-1], str(getattr(current_user, 'username', '') or ''), sc.MIGRATIONS)
            else:
                answer['script'] = sc.script(engine, str(data.get('name') or 'preview'), made)
            return answer
        return serve(work)

    @api.route(base + '/compare_files', methods=['POST'])
    @pga_login_required
    def compare_files():
        """Two states of the structure files against each other (DD-CMP-01 files to files): ``left`` and ``right`` are the working copy ('working' or empty), a branch, a tag or a
        commit. Reads only. ``path`` adds the difference of one object."""
        def work(repo, data):
            answer = sc.compare_states(repo, data.get('left'), data.get('right'))
            if data.get('path'):
                answer['difference'] = sc.state_object_diff(repo, data.get('left'), data.get('right'), str(data.get('path')))
            return answer
        return serve(work)

    @api.route(base + '/plan_files', methods=['POST'])
    @pga_login_required
    def plan_files():
        """The steps that turn the ``left`` structure into the ``right`` one (DD-CMP-04), as a script to read or, with ``write``, the next numbered migration file (DD-CMP-05).
        Nothing is run against any database."""
        def work(repo, data):
            made = sc.plan_states(repo, data.get('left'), data.get('right'), data.get('renames') or [])
            answer = dict(made)
            name = str(data.get('name') or '')
            if data.get('write') is True:
                if not made['steps']:
                    raise sc.SourceControlRefused('The two states have the same structure; there is nothing to migrate.')
                if not holds(WRITE):
                    raise sc.SourceControlRefused('You do not have the permission this needs (%s).' % WRITE)
                answer['path'] = sc.write_migration(repo, name, sc.script(made['engine'], name, made))
                if data.get('commit') is True:
                    answer['commit'] = sc.commit(repo, 'Migration %s' % answer['path'].split('/')[-1], str(getattr(current_user, 'username', '') or ''), sc.MIGRATIONS)
            else:
                answer['script'] = sc.script(made['engine'], name or 'preview', made)
            return answer
        return serve(work)

    @api.route(base + '/deploy', methods=['POST'])
    @pga_login_required
    def deploy_route():
        """Run the plan from the structure files against a connected database (DD-DEP-01 to 05). Everything that can stop it is checked before anything runs, and the
        reasons are in the answer. The environment tag is not read yet, so every target is treated as production: it needs ``dd.deploy.production``, its name typed, and each
        destructive step acknowledged."""
        from . import deploy as dp
        if not holds(DEPLOY):
            return fail('You do not have the permission this needs (%s).' % DEPLOY, 403)

        def work(repo, data):
            import time
            started = time.time()
            side, label = data.get('side') or {}, str(data.get('label') or '')
            engine, value, _warnings = capture_snapshot(app, uid(), side)                # step 3's re-read; step 2's snapshot comes from the same read
            built = sc.layout(engine, value)
            files = sc.read_files(repo, data.get('at') or None)
            if not files:
                raise sc.SourceControlRefused('The repository has no structure files. Write them first.')
            made = sc.plan(engine, files, built, data.get('renames') or [])
            reason = str(data.get('reason') or '').strip()[:500]
            expected = str(data.get('expected_revision') or '')
            if not expected or expected != value.get('revision'):
                raise dp.DeployRefused('Stopped at step 3, the drift check: the database is not what the plan was made against (or no plan was previewed). Preview the plan again and review it.')
            try:
                steps = dp.check_plan(made, data.get('include_drops') is True, data.get('acknowledged') or [], str(data.get('typed') or ''), label)
            except dp.DeployRefused:
                raise
            safeguards = [
                {'step': 1, 'name': 'Window check', 'state': 'not_checked', 'detail': 'The window check is not connected to the Project Manager calendar yet, so no window was checked.' + (' Your reason: %s' % reason if reason else '')},
                {'step': 2, 'name': 'Structure snapshot', 'state': 'ok', 'detail': 'The structure of the %d object(s) the plan touches is kept in the receipt. A data snapshot is not offered, and no copy of the database file was made.' % len(dp.snapshot_of(steps, built))},
                {'step': 3, 'name': 'Drift check', 'state': 'ok', 'detail': 'The database is as it was when the plan was made.'}]
            ran = run_on_target(app, uid(), side, engine, steps)
            record = dp.receipt(engine, label, steps, ran, safeguards, dp.snapshot_of(steps, built), started, str(getattr(current_user, 'username', '') or ''))
            saved = dp.save_receipt(repo, record)
            from pgadmin.cdeadmin.workspace import activity_hooks
            activity_hooks.deploy_finished(uid(), ran['outcome'], duration_ms=int((record['finished_at'] - started) * 1000))
            return {'receipt': record, 'saved': saved}
        from . import deploy as _dp

        def guarded(repo, data):
            try:
                return work(repo, data)
            except _dp.DeployRefused as error:
                raise sc.SourceControlRefused(str(error)) from None
        return serve(guarded)

    def mirror_key(data):
        side = data.get('side') or {}
        return '%s-%s' % (side.get('sid'), side.get('database_target_id') or 'default')

    @api.route(base + '/migrations/status', methods=['POST'])
    @pga_login_required
    def migration_status():
        """The scripts, the target's record and Studio's mirror, compared (DD-GIT-04, 05). ``sync`` makes the mirror match the target (needs the write permission)."""
        from . import migration_record as mr

        def work(repo, data):
            with target_state(app, uid(), data.get('side') or {}, False) as (engine, _endpoint, record):
                if data.get('sync') is True:
                    if not holds(WRITE):
                        raise sc.SourceControlRefused('You do not have the permission this needs (%s).' % WRITE)
                    mr.write_mirror(repo, mirror_key(data), record or [])
                made = mr.status(mr.scripts(repo), record, mr.read_mirror(repo, mirror_key(data)))
            by_number = {f['number']: mr.parse_script(f['text']) for f in mr.scripts(repo)}
            for item in made['items']:
                parsed = by_number.get(item['number'], [])
                item['destructive'] = [{'n': x['n'], 'kind': x['kind'], 'name': x['name']} for x in parsed if x['destructive']]
                item['review'] = sum(1 for x in parsed if x['action'] == 'review')
            made['engine'] = engine
            made['notes'] = [] if record is not None else ['The target has no record table yet. The first run adds %s to it.' % mr.TABLE]
            return made

        def guarded(repo, data):
            try:
                return work(repo, data)
            except mr.MigrationRefused as error:
                raise sc.SourceControlRefused(str(error)) from None
        return serve(guarded)

    @api.route(base + '/migrations/drift', methods=['POST'])
    @pga_login_required
    def migration_drift():
        """Structure drift against the recorded migrations (DD-GIT-05, second reading): the connected database as it is now against the structure the latest applied script
        was written for, plus the files that have moved on since with no script. Reads only."""
        from . import migration_record as mr

        def work(repo, data):
            with target_state(app, uid(), data.get('side') or {}, False) as (engine, _endpoint, record):
                if record is None:
                    raise sc.SourceControlRefused('The target has no migration record, so no migration is recorded as applied to it.')
                built = sc.layout(*capture_snapshot(app, uid(), data.get('side') or {})[:2])
                built = {**built, 'files': [f for f in built['files'] if str(f['name']).lower().split('.')[-1] != mr.TABLE]}      # Studio's own record is not drift
            made = mr.status(mr.scripts(repo), record, [])
            applied = [{'number': i['number'], 'file': i['file']} for i in made['items'] if i['state'] == 'applied' and i['file']]
            there = sc.expected_structure(repo, applied)
            answer = {**sc.compare(there['files'], built), 'engine': engine, 'basis': there['basis']}
            answer['changed_since'] = [i['file'] for i in made['items'] if i['state'] in ('changed', 'missing', 'unknown')]
            try:
                ahead = sc.compare_states(repo, there['basis']['commit'], None)
                answer['unmigrated'] = {'added': ahead['added_total'], 'removed': ahead['removed_total'], 'changed': ahead['changed_total']}
            except sc.SourceControlRefused:
                answer['unmigrated'] = None
            if data.get('path'):
                path = str(data['path'])
                live = next((f for f in built['files'] if f['path'] == path), None)
                answer['difference'] = sc.object_diff(there['files'].get(path, ''), live['content'] if live else '', path)
            return answer
        return serve(work)

    @api.route(base + '/migrations/apply', methods=['POST'])
    @pga_login_required
    def migration_apply():
        """Run one numbered script on the target and record it (DD-GIT-04). Same safeguards as a deploy; every target is treated as production."""
        from . import deploy as dp, migration_record as mr
        if not holds(DEPLOY):
            return fail('You do not have the permission this needs (%s).' % DEPLOY, 403)

        def work(repo, data):
            import time
            started = time.time()
            label = str(data.get('label') or '')
            chosen = data.get('number') if isinstance(data.get('number'), int) and not isinstance(data.get('number'), bool) else None
            with target_state(app, uid(), data.get('side') or {}, True) as (engine, endpoint, record):
                files = mr.scripts(repo)
                state = mr.status(files, record, mr.read_mirror(repo, mirror_key(data)))
                steps, create_table = mr.prepare(next((f for f in files if f['number'] == (chosen if chosen is not None else state['next'])), {'text': '', 'number': -1}), state,
                                                 data.get('acknowledged') or [], str(data.get('typed') or ''), label, chosen)
                script = next(f for f in files if f['number'] == (chosen if chosen is not None else state['next']))
                ran = mr.run_steps(endpoint, engine, script, steps, create_table, str(getattr(current_user, 'username', '') or ''),
                                   lambda ep, plan: dp.execute(ep, plan, engine in dp.TRANSACTIONAL))
            mirror = [r for r in mr.read_mirror(repo, mirror_key(data)) if r.get('number') != script['number']]
            if ran['outcome'] == 'ok' and ran['recorded']:
                mirror.append(ran['row'])
            elif ran['outcome'] == 'unknown':
                mirror.append({**ran['row'], 'outcome': 'unknown'})
            mr.write_mirror(repo, mirror_key(data), mirror)
            from pgadmin.cdeadmin.workspace import activity_hooks
            activity_hooks.deploy_finished(uid(), ran['outcome'], duration_ms=int((time.time() - started) * 1000))
            note = {'ok': 'The script ran and is recorded.' if ran['recorded'] else 'The steps ran but the record row was not written. The script is not recorded.',
                    'failed': 'A step failed. ' + ('Nothing was changed: the whole run was rolled back.' if engine in dp.TRANSACTIONAL else 'The steps before it were applied and stay applied; the script is not recorded.'),
                    'unknown': 'The outcome is unknown. Studio has not retried and will not. Look at the database before doing anything else.'}[ran['outcome']]
            return {'outcome': ran['outcome'], 'recorded': ran['recorded'], 'steps': ran['steps'], 'number': script['number'], 'created_record_table': create_table, 'note': note}

        def guarded(repo, data):
            try:
                return work(repo, data)
            except (mr.MigrationRefused, dp.DeployRefused) as error:
                raise sc.SourceControlRefused(str(error)) from None
        return serve(guarded)

    @api.route(base + '/deploys', methods=['POST'])
    @pga_login_required
    def deploys():
        from . import deploy as dp
        return serve(lambda repo, d: {'items': dp.receipts(repo)} if not d.get('id') else dp.read_receipt(repo, d['id']))

    from . import seed_routes
    seed_routes.add(api, base, serve, app, uid, holds, fail, lambda: str(getattr(current_user, 'username', '') or ''))

    @api.route(base + '/commit', methods=['POST'])
    @pga_login_required
    def commit():
        return serve(lambda repo, d: {**sc.commit(repo, d.get('message'), str(getattr(current_user, 'username', '') or '')), **sc.status(repo)}, write=True)

    @api.route(base + '/branch', methods=['POST'])
    @pga_login_required
    def branch():
        return serve(lambda repo, d: sc.create_branch(repo, d.get('name')), write=True)

    @api.route(base + '/switch', methods=['POST'])
    @pga_login_required
    def switch():
        return serve(lambda repo, d: {**sc.switch_branch(repo, d.get('name')), **sc.status(repo)}, write=True)

    @api.route(base + '/tag', methods=['POST'])
    @pga_login_required
    def tag():
        return serve(lambda repo, d: {'tags': sc.tag(repo, d.get('name'))}, write=True)

    @api.route(base + '/history', methods=['POST'])
    @pga_login_required
    def history():
        return serve(lambda repo, d: {'items': sc.history(repo, d.get('path') or None, int(d.get('limit') or 50))})

    @api.route(base + '/diff', methods=['POST'])
    @pga_login_required
    def diff():
        return serve(lambda repo, d: sc.diff(repo, d.get('base') or None, d.get('target') or None))

    @api.route(base + '/file', methods=['POST'])
    @pga_login_required
    def file_at():
        return serve(lambda repo, d: {'text': sc.file_at(repo, str(d.get('path') or ''), str(d.get('commit') or ''))})

    app.register_blueprint(api)
