##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Who may do what to a job (docs/ANALYTICS_MODULE.md section 10, decision AD-3; AN-SHR-01 to AN-SHR-09).

One model for jobs and job collections: the levels ``view`` < ``edit`` < ``manage`` of ``bi/access.py`` (``BIAccess``), here
over the job tables instead of an endpoint's.  The owner has ``manage``; a grant names a user or a role; a collection's grant
flows down to the jobs and folders in it unless the resource has an override.  A job attached to a project also gets the level
its project role maps to (viewer to view, editor to edit, manager and owner to manage); the highest of everything applies.

No access answers like a missing job, so existence is never disclosed.  Nothing here lends the owner's connection: running or
reading shared content is the runner's own business (``service.py`` and ``cache_engine.py`` key caches by user).
"""

from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from types import SimpleNamespace

from ..bi import access as bi_access
from ..bi.access import BIAccess, NAMES, PRINCIPAL_TYPES, RANK
from ..bi.models import BIError

#: The one "endpoint" of every job and job collection; jobs belong to no connection.
SCOPE = 'bi-jobs'
PROJECT_LEVELS = {'viewer': 'view', 'editor': 'edit', 'manager': 'manage', 'owner': 'manage'}

bi_access.LABELS.setdefault('job', 'job')


def _now():
    return datetime.now(timezone.utc).replace(tzinfo=None)


class JobGrantRepository:
    """Grants, overrides and audit events of jobs and job collections, in the configuration store."""

    def __init__(self, session):
        from pgadmin.model import BIAuditEvent, BIJobAccessOverride, BIJobGrant
        self.s = session
        self.grant, self.override, self.event = BIJobGrant, BIJobAccessOverride, BIAuditEvent

    @staticmethod
    def _present(row):
        user = row.principal_user_id is not None
        return {'grant_id': row.id, 'endpoint_id': SCOPE, 'resource_type': row.resource_type, 'resource_id': row.resource_id,
                'principal_type': 'user' if user else 'role',
                'principal_id': row.principal_user_id if user else row.principal_role_id,
                'level': row.level, 'created_by': row.created_by, 'created_at': row.created_at, 'updated_at': row.created_at}

    def for_principal(self, endpoint_id, user_id, role_ids):
        from sqlalchemy import or_
        conditions = [self.grant.principal_user_id == user_id]
        if role_ids:
            conditions.append(self.grant.principal_role_id.in_(list(role_ids)))
        return [(r.resource_type, r.resource_id, RANK[r.level]) for r in self.s.query(self.grant).filter(or_(*conditions)).all()]

    def overrides(self, endpoint_id):
        return {(r.resource_type, r.resource_id) for r in self.s.query(self.override).all()}

    def list(self, endpoint_id, kind, resource_id):
        rows = self.s.query(self.grant).filter_by(resource_type=kind, resource_id=resource_id).order_by(self.grant.created_at).all()
        return [self._present(r) for r in rows]

    def get(self, grant_id):
        row = self.s.query(self.grant).filter_by(id=grant_id).first()
        return self._present(row) if row else None

    def find(self, endpoint_id, kind, resource_id, principal_type, principal_id):
        column = self.grant.principal_user_id if principal_type == 'user' else self.grant.principal_role_id
        row = self.s.query(self.grant).filter(self.grant.resource_type == kind, self.grant.resource_id == resource_id,
                                              column == principal_id).first()
        return self._present(row) if row else None

    def add(self, *, endpoint_id, kind, resource_id, principal_type, principal_id, level, actor_id):
        row = self.grant(id=str(uuid.uuid4()), resource_type=kind, resource_id=resource_id,
                         principal_user_id=principal_id if principal_type == 'user' else None,
                         principal_role_id=principal_id if principal_type == 'role' else None,
                         level=level, created_by=actor_id, created_at=_now())
        self.s.add(row)
        self.s.commit()
        return self._present(row)

    def set_level(self, grant_id, level):
        row = self.s.query(self.grant).filter_by(id=grant_id).first()
        row.level = level
        self.s.commit()
        return self._present(row)

    def remove(self, grant_id):
        row = self.s.query(self.grant).filter_by(id=grant_id).first()
        if row is not None:
            self.s.delete(row)
            self.s.commit()

    def set_override(self, *, endpoint_id, kind, resource_id, enabled, actor_id):
        row = self.s.query(self.override).filter_by(resource_type=kind, resource_id=resource_id).first()
        if enabled and row is None:
            self.s.add(self.override(id=str(uuid.uuid4()), resource_type=kind, resource_id=resource_id, created_by=actor_id,
                                     created_at=_now()))
        elif not enabled and row is not None:
            self.s.delete(row)
        self.s.commit()

    def purge(self, kind, resource_id):
        count = self.s.query(self.grant).filter_by(resource_type=kind, resource_id=resource_id).delete()
        self.s.query(self.override).filter_by(resource_type=kind, resource_id=resource_id).delete()
        self.s.commit()
        return count

    def audit(self, **event):
        self.s.add(self.event(id=str(uuid.uuid4()), actor_user_id=event.get('actor_id'), action=event['action'],
                              endpoint_id=SCOPE, resource_type=event['kind'], resource_id=event['resource_id'],
                              target_type=event.get('target_type'), target_id=event.get('target_id'),
                              detail=json.dumps(event.get('detail') or {}, sort_keys=True), created_at=_now()))
        self.s.commit()

    def audit_list(self, kind, resource_id, limit=100):
        rows = self.s.query(self.event).filter_by(resource_type=kind, resource_id=resource_id).order_by(
            self.event.created_at.desc()).limit(limit).all()
        return [{'action': r.action, 'actor_user_id': r.actor_user_id, 'endpoint_id': r.endpoint_id, 'target_type': r.target_type,
                 'target_id': r.target_id, 'detail': json.loads(r.detail or '{}'), 'created_at': r.created_at.isoformat()}
                for r in rows]


class SessionDirectory:
    """Users and roles from the application's own tables.  A caller sees their roles and the active users who share one; an
    Administrator sees all.  No search or lookup ever returns an email address."""

    ADMIN_ROLE = 'Administrator'

    def __init__(self, session):
        from pgadmin.model import Role, User
        self.s, self.user_model, self.role_model = session, User, Role

    def _user(self, user_id):
        return self.s.query(self.user_model).filter_by(id=user_id).first()

    def role_ids(self, user_id):
        user = self._user(user_id)
        return {r.id for r in user.roles} if user else set()

    def user(self, user_id):
        row = self._user(user_id)
        if row is None or not row.active:
            return None
        return {'type': 'user', 'id': row.id, 'name': row.username}

    def role(self, role_id):
        row = self.s.query(self.role_model).filter_by(id=role_id).first()
        return {'type': 'role', 'id': row.id, 'name': row.name} if row else None

    def email(self, user_id):                      # for delivery on the server only; never sent to a client
        row = self._user(user_id)
        return (row.email or None) if row is not None and row.active else None

    def _caller(self, caller_id):
        caller = self._user(caller_id)
        if caller is None:
            return None, set(), False
        return caller, {r.id for r in caller.roles}, any(r.name == self.ADMIN_ROLE for r in caller.roles)

    def can_see(self, caller_id, principal_type, principal_id):
        return any(item['id'] == principal_id for item in self.search(caller_id, '', (principal_type,), limit=None))

    def search(self, caller_id, text='', kinds=PRINCIPAL_TYPES, limit=20):
        caller, roles, admin = self._caller(caller_id)
        if caller is None:
            return []
        needle = (text or '').strip().lower()
        items = []
        if 'role' in kinds:
            for row in self.s.query(self.role_model).order_by(self.role_model.name).all():
                if (admin or row.id in roles) and (not needle or needle in row.name.lower()):
                    items.append({'type': 'role', 'id': row.id, 'name': row.name})
        if 'user' in kinds:
            for row in self.s.query(self.user_model).order_by(self.user_model.username).all():
                if not row.active or row.id == caller_id:
                    continue
                if not admin and not ({r.id for r in row.roles} & roles):
                    continue
                if not needle or needle in row.username.lower():
                    items.append({'type': 'user', 'id': row.id, 'name': row.username})
        return items if limit is None else items[:limit]


class _ProjectSnapshot(bi_access._Snapshot):
    """A snapshot in which a job's project role counts like a direct grant, so sharing screens and decisions agree."""

    def __init__(self, access, user_id, endpoint_id, project_rank):
        super().__init__(access, user_id, endpoint_id)
        self._project_rank = project_rank

    def evaluate(self, kind, row):
        owner, direct, inherited, via = super().evaluate(kind, row)
        if kind == 'job':
            direct = max(direct, self._project_rank(self.user_id, getattr(row, 'project_ref', None)))
        return owner, direct, inherited, via


class _JobBIAccess(BIAccess):
    def __init__(self, grants, directory, project_rank):
        super().__init__(grants, directory)
        self._project_rank = project_rank

    def snapshot(self, user_id, endpoint_id):
        return _ProjectSnapshot(self, user_id, endpoint_id, self._project_rank)


class JobAccess:
    """``BIAccess`` over jobs and job collections, plus the project-role level."""

    def __init__(self, session, project_access=None):
        from pgadmin.model import BIJob, BIJobCollection, BIJobPlacement
        self.s, self.Job, self.Collection, self.Placement = session, BIJob, BIJobCollection, BIJobPlacement
        self.project_access = project_access or (lambda project_ref, user_id: None)
        self.access = _JobBIAccess(JobGrantRepository(session), SessionDirectory(session), self._project_rank)
        self.access.register('job', find=self._find_job, rows=self._job_rows, set_owner=self._set_job_owner)
        self.access.register('collection', find=self._find_collection, rows=self._collection_rows,
                             set_owner=self._set_collection_owner)

    # rows as BIAccess reads them ----------------------------------------------------------------------------------------
    def _job_ref(self, row, placement=None):
        placement = placement if placement is not None else self.s.query(self.Placement).filter_by(job_id=row.id).first()
        return SimpleNamespace(id=row.id, user_id=row.user_id, endpoint_id=SCOPE, name=row.name, project_ref=row.project_ref,
                               collection_id=placement.collection_id if placement else None)

    def _find_job(self, endpoint_id, job_id):
        row = self.s.query(self.Job).filter_by(id=job_id).first()
        return self._job_ref(row) if row is not None else None

    def _job_rows(self, endpoint_id):
        placed = {p.job_id: p for p in self.s.query(self.Placement).all()}
        return [self._job_ref(r, placed.get(r.id) or SimpleNamespace(collection_id=None)) for r in self.s.query(self.Job).all()]

    @staticmethod
    def _collection_ref(row):
        return SimpleNamespace(id=row.id, user_id=row.user_id, endpoint_id=SCOPE, name=row.name, parent_id=row.parent_id)

    def _find_collection(self, endpoint_id, collection_id):
        row = self.s.query(self.Collection).filter_by(id=collection_id).first()
        return self._collection_ref(row) if row is not None else None

    def _collection_rows(self, endpoint_id):
        return [self._collection_ref(r) for r in self.s.query(self.Collection).all()]

    def _set_job_owner(self, ref, new_owner_id):
        row = self.s.query(self.Job).filter_by(id=ref.id).first()
        row.user_id = new_owner_id
        self.s.commit()

    def _set_collection_owner(self, ref, new_owner_id):
        row = self.s.query(self.Collection).filter_by(id=ref.id).first()
        row.user_id = new_owner_id
        self.s.commit()

    # the decision -------------------------------------------------------------------------------------------------------
    def _project_rank(self, user_id, project_ref):
        if not project_ref:
            return 0
        role = self.project_access(project_ref, user_id)
        return RANK.get(PROJECT_LEVELS.get(role or '', ''), 0)

    def rank(self, user_id, job_id):
        """0 when there is no access (or no such job); otherwise 1 view, 2 edit, 3 manage."""
        ref = self._find_job(SCOPE, job_id)
        if ref is None:
            return 0
        grant = self.access.snapshot(user_id, SCOPE).rank('job', ref)
        return max(grant, self._project_rank(user_id, ref.project_ref))

    def level(self, user_id, job_id):
        return NAMES.get(self.rank(user_id, job_id))

    def require(self, user_id, job_id, minimum='view', action=None):
        """The job row's ref and the level, or raise: no view access looks like a missing job."""
        rank = self.rank(user_id, job_id)
        if rank < RANK['view']:
            raise bi_access._unavailable('job')
        if rank < RANK[minimum]:
            raise bi_access.BIPermissionDenied(f'{minimum} access is required to {action or "change"} this job')
        return NAMES[rank]

    def visible_ids(self, user_id, minimum='view'):
        """Ids of every job the caller may see, with their level."""
        snap = self.access.snapshot(user_id, SCOPE)
        out = {}
        for ref in self._job_rows(SCOPE):
            rank = max(snap.rank('job', ref), self._project_rank(user_id, ref.project_ref))
            if rank >= RANK[minimum]:
                out[ref.id] = NAMES[rank]
        return out
