##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Jobs, their connections and deprecation records in the configuration store (docs/ANALYTICS_JOB_MODEL.md).

``BIJobService`` works over a SQLAlchemy session (``db.session`` in the application, any ``Session`` in tests).  It owns:
the job lifecycle (WIP, DRAFT, PENDING, APPROVED; an approved job is frozen), saved connections, datasources and
displays, revisions made from an approved job, and the project's deprecation record.  It never stores a credential.
"""

from __future__ import annotations

import copy
import datetime
import hashlib
import json
import re
import uuid
from typing import Any, Mapping

from . import statuses as st
from .checks import review_checks
from .datasource import normalize_datasource, reject_credentials
from .errors import BIJobError, NotPermitted

JOB_TYPES = ('private_local', 'private_common', 'private_shared', 'public_common')
RUN_AS = ('current_user', 'as_user')
MAX_JSON = 4 * 1024 * 1024


class JobNotFound(BIJobError):
    pass


class JobConflict(BIJobError):
    """The job was changed by someone else since it was read."""


class JobFrozen(BIJobError):
    """An approved job cannot be edited."""


def _seal(secret: str) -> str:
    """The secret with a check value in front of it, ready to be encrypted.

    The product's encryption (AES in CFB8 mode) does not authenticate: a wrong key or a damaged value decrypts to random bytes instead of
    failing.  The check value lets a wrong key or damage be told from a real secret, every time.
    """
    return 'sr1:' + hashlib.sha256(secret.encode('utf-8')).hexdigest()[:32] + ':' + secret


def _unseal(plain) -> str:
    try:
        text = plain.decode('utf-8') if isinstance(plain, bytes) else plain
        tag, check, secret = text.split(':', 2)
        if tag == 'sr1' and check == hashlib.sha256(secret.encode('utf-8')).hexdigest()[:32]:
            return secret
    except (UnicodeDecodeError, ValueError, AttributeError):
        pass
    raise BIJobError('the saved credential could not be unlocked', path='git.credentials')


def _vault_key():
    from pgadmin.utils.master_password import get_crypt_key
    return get_crypt_key()


def _now():
    return datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None, microsecond=0)



def _upgraded_dashboards(model: Mapping) -> list:
    """The job's dashboards in the card form: one saved in the earlier form (displays and columns) is read as cards in columns."""
    from .display import normalize_dashboard
    names = [d['name'] for d in model.get('displays', [])]
    out = []
    for board in model.get('dashboards', []):
        if board.get('cards') is None:
            try:
                board = normalize_dashboard(board, names)
            except BIJobError:                             # a dashboard that no longer fits is shown as saved, never dropped
                pass
        out.append(board)
    return out


def _redacted(datasource: Mapping) -> dict:
    """A datasource as a view-level reader sees it: a query's SQL text and model are replaced by a marker (AN-SHR-07)."""
    obj = datasource.get('object') or {}
    if obj.get('kind') != 'query':
        return dict(datasource)
    return {**datasource, 'object': {'kind': 'query', 'name': obj.get('name'), 'redacted': True}}


class BIJobService:
    def __init__(self, session, *, policy: st.Policy | None = None, purge_cache=None, git_root=None, crypt_key=None, project_access=None, project_access_for=None):
        from pgadmin.model import BIGitCredential, BIGitSetting, BIJob, BIJobConnection, BIJobDeprecation
        self.s = session
        self.Job, self.Conn, self.Dep, self.GitSetting, self.GitCredential = BIJob, BIJobConnection, BIJobDeprecation, BIGitSetting, BIGitCredential
        self.crypt_key = crypt_key or _vault_key        # callable -> (available, key): the key derived from the user's unlocked configuration vault
        self.project_access = project_access            # callable(project key) -> the user's access level to it, or None; not set: not checked (tests, headless)
        self.git_root = git_root                          # where the managed Git repositories live (None: only configured repositories)
        self.policy = policy or st.Policy()
        self.purge_cache = purge_cache                    # callable(job_id, datasource) when a job's caches are dropped
        from .access import JobAccess
        # AD-3: levels on jobs.  The project role of the acting user maps onto a level (project_access answers for them).
        # ``project_access_for(ref, user_id)`` answers for any user (delivery asks about owners and recipients, with no signed-in user at all);
        # ``project_access(ref)`` answers only for the signed-in one and is the earlier form.
        self.project_access_for = project_access_for
        self.access = JobAccess(session, project_access=lambda ref, uid: (self.project_access_for(ref, uid) if self.project_access_for
                                                                          else self.project_access(ref) if self.project_access else None))

    # ---- reading ----------------------------------------------------------------------------------------------------
    def _row(self, user_id, job_id, minimum='view', action=None):
        """The job row when the user has at least ``minimum`` access (view, edit, manage); otherwise it looks like a missing job
        (no view access) or answers 403 (view but not enough).  Docs: ANALYTICS_MODULE.md AD-3."""
        from ..bi.access import BIPermissionDenied
        from ..bi.models import BIError
        row = self.s.get(self.Job, job_id)
        if row is None:
            raise JobNotFound('job not found', path=str(job_id))
        try:
            self.access.require(user_id, job_id, minimum, action)
        except BIPermissionDenied as exc:
            raise NotPermitted(str(exc)) from None
        except BIError:
            raise JobNotFound('job not found', path=str(job_id)) from None
        return row

    def _connections(self, job_id):
        return [{'connection_ref': c.connection_ref, 'server_id': c.server_id, 'database_target_id': c.database_target_id,
                 'label': c.label, 'engine': c.engine, 'account_name': c.account_name, 'database_name': c.database_name}
                for c in self.s.query(self.Conn).filter_by(job_id=job_id).order_by(self.Conn.label).all()]

    def _public(self, row, *, detail=True, viewer=None) -> dict:
        model = json.loads(row.model_json or '{}')
        out = {'job_id': row.id, 'name': row.name, 'description': row.description, 'type': row.type, 'status': row.status,
               'revision': row.revision, 'revision_of': ({'job_id': row.revision_of_job_id, 'revision': row.revision_of_revision}
                                                         if row.revision_of_job_id else None),
               'project_ref': row.project_ref, 'collection': row.collection, 'language': row.language,
               'run_as': {'mode': row.run_as_mode, 'account_ref': row.run_as_account_ref}, 'version': row.version,
               'tags': model.get('tags', []), 'created_at': row.created_at, 'updated_at': row.updated_at,
               'frozen': row.status == st.APPROVED}
        dep = self.s.get(self.Dep, row.id)
        out['approval'] = model.get('approval')
        out['deprecated'] = None if dep is None else {
            'target_kind': dep.target_kind, 'replacement_job_id': dep.replacement_job_id, 'reason': dep.reason}
        out['tags'] = self._tags(row.id, model.get('tags', []))
        if viewer is not None:
            level = self.access.level(viewer, row.id)
            out.update({'level': level, 'is_owner': row.user_id == viewer})
        if detail:
            datasources = model.get('datasources', [])
            if viewer is not None and out['level'] == 'view':
                datasources = [_redacted(d) for d in datasources]           # AN-SHR-07: a viewer never sees a query's SQL or model
            out.update({'datasources': datasources, 'displays': model.get('displays', []), 'dashboards': _upgraded_dashboards(model),
                        'parameters': model.get('parameters', []), 'connections': self._connections(row.id)})
        return out

    def _tags(self, job_id, legacy=()):
        from pgadmin.model import BIJobTag
        rows = [r.tag for r in self.s.query(BIJobTag).filter_by(job_id=job_id).order_by(BIJobTag.tag).all()]
        return sorted(set(rows) | {str(t) for t in legacy})

    def jobs_of_project(self, user_id, project_ref) -> list[dict]:
        """What a project reads of the user's jobs attached to it: identity, status, approval and whether each is retired.  Never their content."""
        self._require_project(project_ref, 'viewer')
        keep = ('job_id', 'name', 'type', 'status', 'revision', 'approval', 'deprecated', 'frozen', 'updated_at')
        return [{k: j[k] for k in keep} | {'run_as': j['run_as']['mode']} for j in self.list(user_id, project_ref=project_ref)]

    def require_level(self, user_id, job_id, minimum, action=None):
        """Raise unless the user holds at least ``minimum`` on the job (routes that act on data use this)."""
        self._row(user_id, job_id, minimum, action)

    def get(self, user_id, job_id) -> dict:
        return self._public(self._row(user_id, job_id), viewer=user_id)

    def list(self, user_id, *, type=None, status=None, project_ref=None, include_deprecated=True, trashed=False) -> list[dict]:
        """The jobs the user may see: their own, those granted to them or a role of theirs, and those of a project they belong to.
        A trashed job is listed only for its owner, and only when ``trashed`` is asked for."""
        from pgadmin.model import BIJobTrash
        visible = self.access.visible_ids(user_id)
        gone = {t.job_id for t in self.s.query(BIJobTrash).all()}
        q = self.s.query(self.Job)
        if type:
            q = q.filter_by(type=type)
        if status:
            q = q.filter_by(status=status)
        if project_ref:
            q = q.filter_by(project_ref=project_ref)
        jobs = []
        for r in q.order_by(self.Job.updated_at.desc()).all():
            if r.id not in visible or (r.id in gone) != trashed or (trashed and r.user_id != user_id):
                continue
            out = self._public(r, detail=False, viewer=user_id)
            out['level'] = visible[r.id]
            jobs.append(out)
        return jobs if include_deprecated else [j for j in jobs if not j['deprecated']]

    # ---- writing ----------------------------------------------------------------------------------------------------
    def _save_model(self, row, model):
        text = json.dumps(model, sort_keys=True, default=str)
        if len(text) > MAX_JSON:
            raise BIJobError('the job is too large')
        row.model_json = text
        row.updated_at = _now()
        row.version = (row.version or 1) + 1

    def _editable(self, user_id, job_id, expected_version=None):
        row = self._row(user_id, job_id, 'edit')
        if row.status == st.APPROVED:
            raise JobFrozen('an approved job is frozen: make a new revision instead', path=job_id)
        if expected_version is not None and int(expected_version) != row.version:
            raise JobConflict(f'job version is {row.version}, expected {expected_version}', path=job_id)
        return row

    def create(self, user_id, *, name, type='private_local', description='', project_ref=None, collection='', tags=(),
               language='en') -> dict:
        name = str(name or '').strip()
        if not name:
            raise BIJobError('a job needs a name', path='name')
        if type not in JOB_TYPES:
            raise BIJobError(f'type must be one of {", ".join(JOB_TYPES)}', path='type')
        if type != 'private_local':
            raise BIJobError('jobs kept in the Common Store arrive with the beta; create a private local job', path='type')
        now = _now()
        row = self.Job(id=str(uuid.uuid4()), user_id=user_id, type=type, name=name[:256], description=str(description or ''),
                       status=st.WIP, revision=1, project_ref=project_ref, collection=str(collection or ''), language=language,
                       run_as_mode='current_user', created_at=now, updated_at=now, version=1,
                       model_json=json.dumps({'datasources': [], 'displays': [], 'parameters': [], 'tags': list(tags)}))
        self.s.add(row)
        self.s.commit()
        return self._public(row)

    def update(self, user_id, job_id, patch: Mapping, *, expected_version=None) -> dict:
        row = self._editable(user_id, job_id, expected_version)
        reject_credentials(patch)
        for key in ('name', 'description', 'collection', 'language'):
            if key in patch:
                setattr(row, key, str(patch[key] or ''))
        if 'name' in patch and not row.name.strip():
            raise BIJobError('a job needs a name', path='name')
        model = json.loads(row.model_json or '{}')
        if 'tags' in patch:
            model['tags'] = [str(t) for t in patch['tags']]
        if 'parameters' in patch:
            model['parameters'] = [dict(p) for p in patch['parameters']]
        self._save_model(row, model)
        self.s.commit()
        return self._public(row)

    def set_connections(self, user_id, job_id, connections, *, expected_version=None) -> dict:
        row = self._editable(user_id, job_id, expected_version)
        wanted = {}
        for i, raw in enumerate(connections or []):
            reject_credentials(raw, f'connections[{i}]')
            ref = str(raw.get('connection_ref') or '').strip()
            if not ref:
                raise BIJobError('a connection needs a reference', path=f'connections[{i}].connection_ref')
            wanted[ref] = raw
        model = json.loads(row.model_json or '{}')
        in_use = {d['connection_ref'] for d in model.get('datasources', []) if d.get('connection_ref')}
        removed = in_use - set(wanted)
        if removed:
            raise BIJobError(f'datasources still use: {", ".join(sorted(removed))}', path='connections')
        existing = {c.connection_ref: c for c in self.s.query(self.Conn).filter_by(job_id=job_id).all()}
        for ref, c in existing.items():
            if ref not in wanted:
                self.s.delete(c)
        for ref, raw in wanted.items():
            c = existing.get(ref) or self.Conn(id=str(uuid.uuid4()), job_id=job_id, connection_ref=ref)
            c.server_id = raw.get('server_id')
            c.database_target_id = raw.get('database_target_id')
            c.label, c.engine = str(raw.get('label') or ref)[:256], str(raw.get('engine') or '')[:64]
            c.account_name, c.database_name = str(raw.get('account_name') or '')[:128], str(raw.get('database_name') or '')[:256]
            self.s.add(c)
        self._save_model(row, model)
        self.s.commit()
        return self._public(row)

    def set_datasource(self, user_id, job_id, raw: Mapping, *, expected_version=None) -> dict:
        row = self._editable(user_id, job_id, expected_version)
        model = json.loads(row.model_json or '{}')
        ds = self._resolve_join(model, raw)
        refs = {c.connection_ref for c in self.s.query(self.Conn).filter_by(job_id=job_id).all()}
        if ds.get('connection_ref') and ds['connection_ref'] not in refs:
            raise BIJobError('choose one of the job\'s connections first', path='datasource.connection_ref')
        self._check_events(job_id, ds)
        others = [d for d in model.get('datasources', []) if d['name'] != ds['name']]
        model['datasources'] = others + [ds]
        self._save_model(row, model)
        self.s.commit()
        return self._public(row)

    def _check_events(self, job_id: str, ds: dict) -> None:
        """A server event is a Firebird feature today: refuse an event trigger on another engine instead of saving one that never fires."""
        from .event_watcher import event_names
        if not event_names(ds):
            return
        conn = self.s.query(self.Conn).filter_by(job_id=job_id, connection_ref=ds.get('connection_ref')).first()
        if conn is None or 'firebird' not in (conn.engine or '').lower():
            raise BIJobError('a server event trigger needs a Firebird connection (other engines publish no events yet)', path='datasource.cache.refresh')
        if not conn.database_target_id:
            raise BIJobError('a server event trigger needs a connection with a registered database', path='datasource.cache.refresh')

    def _resolve_join(self, model: dict, raw: Mapping) -> dict:
        """Normalise a datasource; a joined one is also checked against the job's other datasources and given its column types."""
        ds = normalize_datasource(raw)
        if ds['mode'] != 'joined':
            return ds
        sources = {d['name']: d for d in model.get('datasources', []) if d['name'] != ds['name']}
        d = ds['derived']
        for name in d['inputs']:
            src = sources.get(name)
            if src is None:
                raise BIJobError(f'datasource {name} is not in this job', path=f'datasource.derived.{name}')
            if src['mode'] == 'live':
                raise BIJobError(f'{name} is live: a join across connections runs on the local cache, so every input must be cached', path=name)
            if src['mode'] == 'joined':
                raise BIJobError(f'{name} is itself a join; join its inputs instead', path=name)
            if (src.get('security') or {}).get('policies'):
                raise BIJobError(f'{name} has row or column security and cannot be joined yet', path=name)
            if not src.get('columns'):
                raise BIJobError(f'{name} has no column list yet; refresh it or choose its columns first', path=name)

        def column(side):
            found = next((c for c in sources[side['source']]['columns'] if c['name'] == side['column']), None)
            if found is None:
                raise BIJobError(f'column {side["column"]} is not in datasource {side["source"]}', path=f'{side["source"]}.{side["column"]}')
            return found

        for j in d['joins']:
            for c in j['on']:
                column(c['left'])
                column(c['right'])
        typed = []
        for c in d['select']:
            found = column(c)
            if found.get('hidden') or found.get('redacted'):
                raise BIJobError(f'column {c["column"]} of {c["source"]} is hidden or redacted and cannot be an output column', path=c['as'])
            typed.append({'name': c['as'], 'type': found.get('type') or '', 'hidden': False, 'redacted': False, 'nullable': True, 'primary_key': False})
        ds['columns'] = typed
        return ds

    def preview_join(self, user_id, job_id, raw: Mapping) -> dict:
        """The FirebirdSQL a join definition runs, and its output columns, without saving it."""
        from .join_engine import build_join_sql
        row = self._row(user_id, job_id)
        model = json.loads(row.model_json or '{}')
        ds = self._resolve_join(model, dict(raw, mode='joined'))
        sources = {d['name']: d for d in model.get('datasources', [])}
        schema = lambda name: [c['name'] for c in sources[name]['columns']]      # noqa: E731
        return {'sql': build_join_sql(ds['derived'], schema, lambda name: name, readable=True), 'columns': ds['columns'],
                'derived': ds['derived']}

    def remove_datasource(self, user_id, job_id, name, *, expected_version=None) -> dict:
        row = self._editable(user_id, job_id, expected_version)
        model = json.loads(row.model_json or '{}')
        used = [d['name'] for d in model.get('displays', []) if name in (d.get('datasources') or [])]
        if used:
            raise BIJobError(f'displays still use it: {", ".join(used)}', path=name)
        joined = [d['name'] for d in model.get('datasources', []) if name in (d.get('derived') or {}).get('inputs', []) and d['name'] != name]
        if joined:
            raise BIJobError(f'joined datasources still use it: {", ".join(joined)}', path=name)
        gone = [d for d in model.get('datasources', []) if d['name'] == name]
        model['datasources'] = [d for d in model.get('datasources', []) if d['name'] != name]
        self._save_model(row, model)
        self.s.commit()
        if self.purge_cache:
            for d in gone:
                self.purge_cache(job_id, d)
        return self._public(row)

    def set_display(self, user_id, job_id, display: Mapping, *, expected_version=None) -> dict:
        from .display import normalize_display
        row = self._editable(user_id, job_id, expected_version)
        model = json.loads(row.model_json or '{}')
        entry = normalize_display(display, [d['name'] for d in model.get('datasources', [])])
        previous = next((d for d in model.get('displays', []) if d.get('id') == display.get('id') or d['name'] == entry['name']), None)
        entry['id'] = (previous or {}).get('id') or str(display.get('id') or uuid.uuid4())
        model['displays'] = [d for d in model.get('displays', []) if d['id'] != entry['id'] and d['name'] != entry['name']] + [entry]
        self._save_model(row, model)
        self.s.commit()
        return self._public(row)

    def remove_display(self, user_id, job_id, name, *, expected_version=None) -> dict:
        row = self._editable(user_id, job_id, expected_version)
        model = json.loads(row.model_json or '{}')
        if not any(d['name'] == name for d in model.get('displays', [])):
            raise JobNotFound('display not found', path=name)
        used = [b['name'] for b in model.get('dashboards', []) if name in b.get('displays', [])]
        if used:
            raise BIJobError(f'dashboards still show it: {", ".join(used)}', path=name)
        model['displays'] = [d for d in model.get('displays', []) if d['name'] != name]
        self._save_model(row, model)
        self.s.commit()
        return self._public(row)

    def set_dashboard(self, user_id, job_id, dashboard: Mapping, *, expected_version=None) -> dict:
        from .display import normalize_dashboard
        row = self._editable(user_id, job_id, expected_version)
        model = json.loads(row.model_json or '{}')
        entry = normalize_dashboard(dashboard, [d['name'] for d in model.get('displays', [])])
        previous = next((b for b in model.get('dashboards', []) if b.get('id') == dashboard.get('id') or b['name'] == entry['name']), None)
        entry['id'] = (previous or {}).get('id') or str(dashboard.get('id') or uuid.uuid4())
        model['dashboards'] = [b for b in model.get('dashboards', []) if b['id'] != entry['id'] and b['name'] != entry['name']] + [entry]
        self._save_model(row, model)
        self.s.commit()
        return self._public(row)

    def remove_dashboard(self, user_id, job_id, name, *, expected_version=None) -> dict:
        row = self._editable(user_id, job_id, expected_version)
        model = json.loads(row.model_json or '{}')
        if not any(b['name'] == name for b in model.get('dashboards', [])):
            raise JobNotFound('dashboard not found', path=name)
        model['dashboards'] = [b for b in model.get('dashboards', []) if b['name'] != name]
        self._save_model(row, model)
        self.s.commit()
        return self._public(row)

    def import_superset(self, user_id, job_id, data: bytes, connection_ref: str, *, apply: bool = True, expected_version=None) -> dict:
        return self.import_bundle(user_id, job_id, 'superset', data, connection_ref, apply=apply, expected_version=expected_version)

    def import_bundle(self, user_id, job_id, source: str, data: bytes, connection_ref: str, *, apply: bool = True,
                      expected_version=None) -> dict:
        """Import another BI tool's export (``superset`` or ``metabase``) into the job.

        ``apply=False`` returns the plan and loss report without changing the job.  Imports only add: names are made distinct.
        """
        from . import job_ddn, metabase_import, superset_import
        reader = {'superset': superset_import, 'metabase': metabase_import, 'ddn': job_ddn}.get(source)
        if reader is None:
            raise BIJobError('the source must be superset, metabase or ddn', path='source')
        plan_import, read_bundle = reader.plan_import, reader.read_bundle
        row = self._editable(user_id, job_id, expected_version)
        refs = {c.connection_ref for c in self.s.query(self.Conn).filter_by(job_id=job_id).all()}
        if connection_ref not in refs:
            raise BIJobError('choose one of the job\'s connections for the imported datasources', path='connection_ref')
        model = json.loads(row.model_json or '{}')
        existing = {key: [x['name'] for x in model.get(key, [])] for key in ('datasources', 'displays', 'dashboards')}
        extra = {'connections': self._connections(job_id)} if source == 'ddn' else {}
        plan = plan_import(read_bundle(data), connection_ref, existing, **extra)
        return self._finish_plan(row, model, plan, apply)

    def convert_legacy(self, user_id, job_id, designs: list, connection_ref: str, *, apply: bool = True, expected_version=None) -> dict:
        """Convert the earlier BI questions and dashboards (``designs``: ``{design_id, kind, name, model}``) into this job.

        Additive, like an import; the earlier designs are not touched.  ``apply=False`` returns the plan and loss report only.
        """
        from .legacy_convert import plan_conversion
        row = self._editable(user_id, job_id, expected_version)
        refs = {c.connection_ref for c in self.s.query(self.Conn).filter_by(job_id=job_id).all()}
        if connection_ref not in refs:
            raise BIJobError('choose one of the job\'s connections for the converted datasources', path='connection_ref')
        model = json.loads(row.model_json or '{}')
        existing = {key: [x['name'] for x in model.get(key, [])] for key in ('datasources', 'displays', 'dashboards')}
        plan = plan_conversion([d for d in designs if d['kind'] == 'question'], [d for d in designs if d['kind'] == 'dashboard'],
                               connection_ref, existing)
        return self._finish_plan(row, model, plan, apply)

    def _finish_plan(self, row, model: dict, plan: dict, apply: bool) -> dict:
        counts = {k: len(plan[k]) for k in ('datasources', 'displays', 'dashboards')}
        if apply:
            for key in ('datasources', 'displays', 'dashboards'):
                for item in plan[key]:
                    if key != 'datasources':
                        item['id'] = item.get('id') or str(uuid.uuid4())
                model[key] = model.get(key, []) + plan[key]
            self._save_model(row, model)
            self.s.commit()
        return {'applied': apply, 'counts': counts, 'report': plan['report'], 'job': self._public(row) if apply else None}

    def import_monitoring(self, user_id, ddn_text: str, title: str = '') -> dict:
        """A new WIP job holding a monitoring dashboard as static metric cards (AN-DASH-13).  ``report`` says what was left out."""
        from .monitoring_import import monitoring_dashboard
        plan = monitoring_dashboard(ddn_text, title)
        job = self.create(user_id, name=plan['name'], description=f'Imported monitoring snapshot{(" observed " + plan["observed_at"]) if plan["observed_at"] else ""}. '
                                                                'The values are a snapshot, not live.')
        saved = self.set_dashboard(user_id, job['job_id'], {'name': plan['name'][:100], 'title': plan['title'], 'cards': plan['cards']})
        return dict(saved, report=plan['report'])

    def export_bundle(self, user_id, job_id, target: str) -> dict:
        """Export the job as another BI tool's bundle (``superset`` or ``metabase``): ``{filename, content_b64, counts, report}``.  Read-only."""
        import base64
        from . import job_ddn, metabase_export, superset_export
        self._row(user_id, job_id, 'edit', 'export')              # an export carries the SQL a viewer must not see
        exporter = {'superset': superset_export.export_job, 'metabase': metabase_export.export_job, 'ddn': job_ddn.export_job}.get(target)
        if exporter is None:
            raise BIJobError('the target must be superset, metabase or ddn', path='target')
        data, info = exporter(self.get(user_id, job_id))
        return {**info, 'content_b64': base64.b64encode(data).decode('ascii'), 'size': len(data)}

    def set_run_as(self, user_id, job_id, mode, account_ref=None, *, expected_version=None) -> dict:
        self._row(user_id, job_id, 'manage', 'change the run-as identity of')     # it names whose account the job runs as
        row = self._editable(user_id, job_id, expected_version)
        if mode not in RUN_AS:
            raise BIJobError(f'run as must be one of {", ".join(RUN_AS)}', path='run_as.mode')
        if mode == 'as_user' and not account_ref:
            raise BIJobError('"as user" needs a registered service account', path='run_as.account_ref')
        row.run_as_mode, row.run_as_account_ref = mode, (account_ref if mode == 'as_user' else None)
        self._save_model(row, json.loads(row.model_json or '{}'))
        self.s.commit()
        return self._public(row)

    # ---- status, revisions, location, deprecation -------------------------------------------------------------------
    def checks(self, user_id, job_id) -> list[dict]:
        job = self.get(user_id, job_id)
        return [{'name': c.name, 'ok': c.ok, 'severity': c.severity, 'detail': c.detail} for c in review_checks(job)]

    def move_status(self, user_id, job_id, target, *, comment='') -> dict:
        # requesting approval needs edit; approving, which freezes the job, needs manage (AD-3)
        row = self._row(user_id, job_id, 'manage' if target == st.APPROVED else 'edit',
                        'approve' if target == st.APPROVED else 'change the status of')
        job = self._public(row)
        new = st.move(job, target, user=user_id, policy=self.policy, checks=review_checks)
        row.status = new
        model = json.loads(row.model_json or '{}')
        if new == st.APPROVED:                            # the job is frozen from here, so this is the record of its approval
            model['approval'] = {'by': self._approver(user_id), 'at': _now().isoformat(), 'comment': str(comment or '')[:500]}
        self._save_model(row, model)
        self.s.commit()
        out = self._public(row)
        out['git'] = self._auto_commit(user_id, job_id, f'status {new}')
        out['deprecation_proposal'] = None
        proposal = st.propose_deprecation(out) if new == st.APPROVED else None
        if proposal:
            out['deprecation_proposal'] = {'job_id': proposal.job_id, 'revision': proposal.revision, 'target_kind': proposal.target_kind,
                                           'replacement_job_id': proposal.replacement_job_id, 'reason': proposal.reason}
        return out

    # ---- Git history -------------------------------------------------------------------------------------------------
    def git_settings(self, scope: str, scope_ref: str = '') -> dict:
        """The settings stored at one scope (only the keys that scope sets)."""
        row = self.s.query(self.GitSetting).filter_by(scope=scope, scope_ref=scope_ref or '').one_or_none()
        return json.loads(row.settings_json) if row else {}

    def set_git_settings(self, scope: str, scope_ref: str, raw: Mapping) -> dict:
        """Replace the settings of one scope (``application``, ``project`` or ``project_override``); there is no per-job scope."""
        from . import git_store
        if scope not in git_store.SCOPES:
            raise BIJobError(f'the scope must be one of {", ".join(git_store.SCOPES)}', path='scope')
        scope_ref = '' if scope == 'application' else str(scope_ref or '').strip()
        if scope != 'application' and not scope_ref:
            raise BIJobError('a project setting needs the project', path='scope_ref')
        clean = git_store.normalize_settings(raw)
        row = self.s.query(self.GitSetting).filter_by(scope=scope, scope_ref=scope_ref).one_or_none()
        if row is None:
            row = self.GitSetting(id=str(uuid.uuid4()), scope=scope, scope_ref=scope_ref, settings_json='{}', updated_at=_now())
            self.s.add(row)
        row.settings_json, row.updated_at = json.dumps(clean, sort_keys=True), _now()
        self.s.commit()
        return clean

    def project_git(self, project_ref: str, *, administrator: bool = False) -> dict:
        """What a project's Git settings say at each scope and what is in force, and which of them the signed-in user may change."""
        ref = self._project_ref(project_ref)
        self._require_project(ref, 'viewer')
        level = self._ACCESS_RANK.get(self.project_access(ref) if self.project_access else 'owner', 0)
        return {'project_ref': ref, 'application': self.git_settings('application'), 'project': self.git_settings('project', ref),
                'override': self.git_settings('project_override', ref), 'effective': self.effective_git(ref),
                'can_edit_project': level >= self._ACCESS_RANK['manager'], 'can_edit_override': bool(administrator),
                'can_set_repository': bool(administrator)}

    def set_project_git(self, project_ref: str, scope: str, raw: Mapping, *, administrator: bool = False) -> dict:
        """Replace one project scope.  A key that is not given is inherited.  The project setting needs manager access to the project;
        the project override and the repository folder (a path on this machine's disk) are for an administrator."""
        ref = self._project_ref(project_ref)
        if scope not in ('project', 'project_override'):
            raise BIJobError('the scope must be project or project_override', path='scope')
        if scope == 'project_override':
            if not administrator:
                raise NotPermitted('only an administrator may change a project override')
        else:
            self._require_project(ref, 'manager')
        if isinstance(raw, Mapping) and 'repository' in raw and not administrator:
            raise NotPermitted('only an administrator may choose the repository folder')
        self.set_git_settings(scope, ref, raw)
        return self.project_git(ref, administrator=administrator)

    @staticmethod
    def _project_ref(project_ref) -> str:
        ref = str(project_ref or '').strip()
        if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]{0,79}', ref):
            raise BIJobError('the project is not valid', path='project_ref')
        return ref

    def effective_git(self, project_ref: str | None = None) -> dict:
        """The settings in force: the application default, overridden by the project's setting, overridden by the project's override."""
        from . import git_store
        return git_store.resolve(self.git_settings('application'), self.git_settings('project', project_ref) if project_ref else None,
                                 self.git_settings('project_override', project_ref) if project_ref else None)

    def _git_target(self, row, user_id):
        from . import git_store
        self._require_project(row.project_ref, 'editor')           # a job that lost its project must not keep writing into the project's repository
        settings = self.effective_git(row.project_ref)
        if not settings['enabled']:
            raise BIJobError('Git history is not turned on for this job (see the application or project Git settings)', path='git')
        managed = not settings['repository']
        if managed and self.git_root is None:
            raise BIJobError('no repository is set and no managed repository location is available', path='git.repository')
        path = git_store.managed_repository(self.git_root, row.project_ref, user_id) if managed else settings['repository']
        return settings, path, managed, git_store.job_path(settings, row.id, path)

    def commit_to_git(self, user_id, job_id, *, trigger: str = 'manual', message: str = '') -> dict:
        """Commit the job's SBN file to its repository (local only; never pushed).  ``state`` is ``committed`` or ``unchanged``."""
        import hashlib
        from . import git_store, job_ddn
        row = self._row(user_id, job_id, 'edit')
        settings, path, managed, rel = self._git_target(row, user_id)
        root = git_store.ensure_repository(path, settings['branch'], create=managed)
        job = self._public(row)
        data, _ = job_ddn.export_job(job)
        trailers = {'Job-Id': row.id, 'Job-Revision': row.revision, 'Job-Status': row.status, 'SBN-SHA256': hashlib.sha256(data).hexdigest()}
        if row.status == st.APPROVED and job.get('approval'):
            trailers['Approved-By'] = job['approval']['by']
        subject = f'job({row.name}): {str(message).strip() or trigger} [{row.status}]'
        result = git_store.commit_file(root, rel, data, subject=subject, trailers=trailers, author=self._approver(user_id))
        return dict(result, repository=str(root), branch=settings['branch'], trigger=trigger)

    def _auto_commit(self, user_id, job_id, trigger: str):
        """The commit that follows a status change when it is switched on; a failure is reported and never undoes the change."""
        row = self._row(user_id, job_id, 'edit')
        settings = self.effective_git(row.project_ref)
        if not (settings['enabled'] and settings['commit_on_status']):
            return None
        try:
            return self.commit_to_git(user_id, job_id, trigger=trigger)
        except Exception as exc:                          # noqa: BLE001 - Git trouble must not block a status move
            return {'state': 'failed', 'error': str(exc)}

    def restore_from_git(self, user_id, job_id, commit: str) -> dict:
        """Bring a job back as it was at a commit of its history, as a NEW job; the job itself is not changed (an approved one stays frozen).

        The new job starts at WIP with the same connections, and its content is read through the ordinary job-file import.
        """
        from . import git_store
        row = self._row(user_id, job_id, 'edit', 'restore from the history of')       # past content carries the SQL a viewer must not see
        settings, path, _, rel = self._git_target(row, user_id)
        data = git_store.read_at(git_store.ensure_repository(path, settings['branch'], create=False), rel, commit)
        connections = self._connections(job_id)
        if not connections:
            raise BIJobError('this job has no connection to read the restored datasources through; add one first', path='connections')
        short = str(commit).strip()[:8]
        new_id = self.create(user_id, name=f'{row.name} (restored {short})'[:256], description=row.description)['job_id']
        try:
            self.set_connections(user_id, new_id, connections)
            result = self.import_bundle(user_id, new_id, 'ddn', data, connections[0]['connection_ref'])
        except Exception:
            self.delete(user_id, new_id)                    # a failed restore leaves nothing behind
            raise
        return {'job': result['job'], 'report': result['report'], 'counts': result['counts'], 'commit': short}

    def git_history(self, user_id, job_id, limit: int = 50) -> dict:
        """The commits that changed the job's file; empty when Git is off or the repository does not exist yet."""
        from . import git_store
        row = self._row(user_id, job_id)
        settings = self.effective_git(row.project_ref)
        if not settings['enabled']:
            return {'enabled': False, 'commits': []}
        _, path, managed, rel = self._git_target(row, user_id)
        try:
            root = git_store.ensure_repository(path, settings['branch'], create=False)
        except BIJobError:
            if managed:
                return {'enabled': True, 'repository': str(path), 'path': rel, 'commits': [], 'remote': '', 'can_sync': False}
            raise
        return {'enabled': True, 'repository': str(root), 'path': rel, 'commits': git_store.history(root, rel, limit),
                'remote': settings['remote'], 'can_sync': bool(settings['remote'] and settings['repository'])}

    # ---- Git credentials and remote operations --------------------------------------------------------------------------
    def _key(self) -> str:
        present, key = self.crypt_key()
        if not present or not key:
            raise BIJobError('the credential vault is locked; unlock it and try again', path='git.credentials')
        return key

    def save_git_credential(self, user_id, host: str, username: str, secret: str, kind: str = 'token') -> dict:
        """Save (or replace) the user's credential for one Git host.  The secret is encrypted under the vault key and never returned."""
        from pgadmin.utils.crypto import encrypt
        from . import git_store
        host = str(host or '').strip().lower()
        if not git_store._HOST.match(host):
            raise BIJobError('give the host name only, such as git.example.com', path='git.credentials.host')
        username = str(username or '').strip()
        if len(username) > 256 or any(ord(c) < 32 or ord(c) == 127 for c in username):
            raise BIJobError('the user name is not valid', path='git.credentials.username')
        if kind not in ('token', 'password'):
            raise BIJobError('the kind must be token or password', path='git.credentials.kind')
        if not isinstance(secret, str) or not secret or len(secret) > 4096 or any(c in secret for c in '\x00\r\n'):
            raise BIJobError('the token or password is empty or not valid', path='git.credentials.secret')
        cipher = encrypt(_seal(secret), self._key())
        row = self.s.query(self.GitCredential).filter_by(user_id=user_id, host=host).one_or_none()
        now = _now()
        if row is None:
            row = self.GitCredential(id=str(uuid.uuid4()), user_id=user_id, host=host, created_at=now)
            self.s.add(row)
        row.username, row.kind, row.secret, row.updated_at = username, kind, cipher, now
        self.s.commit()
        return self._credential_view(row)

    @staticmethod
    def _credential_view(row) -> dict:
        return {'host': row.host, 'username': row.username, 'kind': row.kind, 'updated_at': row.updated_at.isoformat() if row.updated_at else None}

    def git_credentials(self, user_id) -> list[dict]:
        """The user's saved credentials, without their secrets."""
        return [self._credential_view(r) for r in self.s.query(self.GitCredential).filter_by(user_id=user_id).order_by(self.GitCredential.host).all()]

    def delete_git_credential(self, user_id, host: str) -> None:
        row = self.s.query(self.GitCredential).filter_by(user_id=user_id, host=str(host or '').strip().lower()).one_or_none()
        if row is None:
            raise JobNotFound('no credential is saved for that host', path=str(host))
        self.s.delete(row)
        self.s.commit()

    def _credential(self, user_id, remote: Mapping) -> dict | None:
        """The user's credential for an https remote's host, decrypted for one command; ``None`` for a local remote or when none is saved."""
        if remote['kind'] != 'https':
            return None
        row = self.s.query(self.GitCredential).filter_by(user_id=user_id, host=remote['host']).one_or_none()
        if row is None:
            return None
        from pgadmin.utils.crypto import decrypt
        try:
            secret = _unseal(decrypt(row.secret, self._key()))
        except BIJobError:
            raise
        except Exception:                                  # noqa: BLE001 - say nothing about why
            raise BIJobError('the saved credential could not be unlocked', path='git.credentials') from None
        return {'username': row.username, 'secret': secret}

    def clone_repository(self, user_id, url: str, folder: str, branch: str = 'main') -> dict:
        """Clone a remote repository into a new or empty folder, using the user's saved credential for its host.  Nothing is changed in the settings."""
        from . import git_store
        remote = git_store.validate_remote(url)
        branch = git_store.normalize_settings({'branch': branch})['branch']
        return git_store.clone(remote, folder, branch, credential=self._credential(user_id, remote))

    def _remote_target(self, row):
        from . import git_store
        settings = self.effective_git(row.project_ref)
        if not settings['enabled']:
            raise BIJobError('Git history is not turned on for this job (see the application or project Git settings)', path='git')
        if not settings['repository']:
            raise BIJobError('a remote needs a repository folder of your own; the repositories ScratchBird Studio keeps itself stay on this machine', path='git.repository')
        if not settings['remote']:
            raise BIJobError('no remote is set in the Git settings', path='git.remote')
        remote = git_store.validate_remote(settings['remote'])
        return remote, git_store.ensure_repository(settings['repository'], settings['branch'], create=False), settings['branch']

    def git_pull(self, user_id, job_id) -> dict:
        """Bring the job's repository up to date with its remote, by fast-forward only."""
        from . import git_store
        remote, root, branch = self._remote_target(self._row(user_id, job_id, 'manage', 'push or pull'))
        return dict(git_store.pull(root, remote, branch, credential=self._credential(user_id, remote)), repository=str(root), remote=remote['url'])

    def git_push(self, user_id, job_id) -> dict:
        """Send the job's repository branch to its remote.  Never forced; only on the user's request, never as part of a status change."""
        from . import git_store
        remote, root, branch = self._remote_target(self._row(user_id, job_id, 'manage', 'push or pull'))
        return dict(git_store.push(root, remote, branch, credential=self._credential(user_id, remote)), repository=str(root), remote=remote['url'])

    def _approver(self, user_id) -> str:
        """Who is recorded as having approved: the user's sign-in name."""
        from pgadmin.model import User
        user = self.s.get(User, user_id)
        return str(getattr(user, 'username', None) or getattr(user, 'email', None) or user_id)

    def new_revision(self, user_id, job_id) -> dict:
        row = self._row(user_id, job_id, 'edit')
        fields = st.new_revision(self._public(row), user=user_id, policy=self.policy)
        now = _now()
        revised = json.loads(row.model_json or '{}')
        revised.pop('approval', None)                       # a new revision starts unapproved
        copy_row = self.Job(
            id=str(uuid.uuid4()), user_id=user_id, type=row.type, name=row.name, description=row.description, status=fields['status'],
            revision=fields['revision'], revision_of_job_id=row.id, revision_of_revision=fields['revision_of']['revision'],
            project_ref=row.project_ref, collection=row.collection, language=row.language, run_as_mode='current_user',
            run_as_account_ref=None, model_json=json.dumps(revised, sort_keys=True, default=str), created_at=now, updated_at=now, version=1)
        self.s.add(copy_row)
        for c in self.s.query(self.Conn).filter_by(job_id=job_id).all():
            self.s.add(self.Conn(id=str(uuid.uuid4()), job_id=copy_row.id, connection_ref=c.connection_ref, server_id=c.server_id,
                                 database_target_id=c.database_target_id, label=c.label, engine=c.engine, account_name=c.account_name,
                                 database_name=c.database_name))
        self.s.commit()
        return self._public(copy_row)

    def move_type(self, user_id, job_id, new_type) -> dict:
        row = self._row(user_id, job_id, 'manage', 'change the type of')
        if new_type not in JOB_TYPES:
            raise BIJobError(f'type must be one of {", ".join(JOB_TYPES)}', path='type')
        if new_type != 'private_local':
            raise BIJobError('moving a job to the Common Store arrives with the beta', path='type')
        if not self.policy.allows(user_id, f'type:{row.type}->{new_type}', self._public(row, detail=False)):
            raise st.StatusError('Policy does not allow this move')
        row.type = new_type
        row.updated_at = _now()
        self.s.commit()
        return self._public(row)

    _ACCESS_RANK = {'viewer': 1, 'editor': 2, 'manager': 3, 'owner': 4}

    def _require_project(self, project_ref, minimum: str = 'editor') -> None:
        """The signed-in user must hold at least ``minimum`` access to the project; checked wherever a job uses the project's shared things."""
        if not project_ref or self.project_access is None:
            return
        level = self.project_access(project_ref)
        if self._ACCESS_RANK.get(level, 0) < self._ACCESS_RANK[minimum]:
            raise NotPermitted(f'you do not have {minimum} access to project {project_ref}')

    def attach_project(self, user_id, job_id, project_ref) -> dict:
        """Attach the job to a project (or, with no project, detach it).  Attaching needs editor access to the project."""
        row = self._row(user_id, job_id, 'manage', 'attach a project to')                   # attaching records a link; an approved job's content is unchanged
        ref = str(project_ref or '').strip()
        if ref and not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]{0,79}', ref):
            raise BIJobError('the project is not valid', path='project_ref')
        self._require_project(ref, 'editor')
        row.project_ref = ref or None
        row.updated_at = _now()
        self.s.commit()
        return self._public(row)

    def confirm_deprecation(self, user_id, job_id, *, target_kind, replacement_job_id=None, reason='') -> dict:
        row = self._row(user_id, job_id, 'manage', 'retire')
        if row.status != st.APPROVED:
            raise BIJobError('only an approved job is deprecated', path=job_id)
        st.Deprecation(job_id, row.revision, target_kind, replacement_job_id)      # validates the target before any lookup
        repl = None
        if target_kind == 'replacement':
            repl = self._row(user_id, replacement_job_id)
            if repl.status != st.APPROVED:
                raise BIJobError('the replacement must be approved', path='replacement_job_id')
        if not self.policy.allows(user_id, 'deprecate', self._public(row, detail=False)):
            raise st.StatusError('Policy does not allow deprecation')
        dep = st.Deprecation(job_id, row.revision, target_kind, replacement_job_id, repl.revision if repl else None, reason)
        record = self.s.get(self.Dep, job_id) or self.Dep(job_id=job_id)
        record.job_revision, record.target_kind = dep.revision, dep.target_kind
        record.replacement_job_id, record.replacement_revision = dep.replacement_job_id, dep.replacement_revision
        record.reason, record.confirmed_by, record.created_at = dep.reason[:500], user_id, _now()
        self.s.add(record)
        self.s.commit()
        return self._public(row)

    def delete(self, user_id, job_id) -> None:
        row = self._row(user_id, job_id, 'manage', 'delete')
        if row.status == st.APPROVED:
            raise JobFrozen('an approved job is deprecated, not deleted', path=job_id)
        model = json.loads(row.model_json or '{}')
        self.s.query(self.Conn).filter_by(job_id=job_id).delete()
        self.s.delete(row)
        self.s.commit()
        self.access.access.purge('job', job_id)                  # its grants and inheritance override go with it
        if self.purge_cache:
            for d in model.get('datasources', []):
                self.purge_cache(job_id, d)
