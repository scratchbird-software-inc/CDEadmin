##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Organising jobs: collections, tags, pins, bookmarks, recents, trash, duplicate (docs/ANALYTICS_MODULE.md AN-LIB, AD-2).

Organisation lives in tables beside the job row (``cde_bi_job_collection``, ``_placement``, ``_tag``, ``_user_state``, ``_trash``),
never on it: filing, tagging, pinning or trashing a job does not change its revision or its version, so an approved (frozen) job can
still be organised (AN-LIB-21).  Who may do what follows the levels of ``access.py``: view may bookmark and open; edit may tag, move,
rename (unless frozen) and duplicate; manage may trash and delete.  An approved job is never trashed or deleted: it is archived
through its deprecation (AN-LIB-18).
"""

from __future__ import annotations

import json
import uuid
from typing import Any

from .errors import BIJobError
from .service import JobFrozen, JobNotFound, _now
from . import statuses as st

MAX_DEPTH = 16
MAX_TAG = 64
MAX_TAGS = 32
DEFAULT_TRASH_BYTES = 256 * 1024 * 1024
RECENT_LIMIT = 20
EMPTY_WORD = 'EMPTY'


class BIJobLibrary:
    def __init__(self, service):
        from pgadmin.model import (BIJobCollection, BIJobLimit, BIJobPlacement, BIJobTag, BIJobTrash, BIJobUserState)
        self.svc, self.s, self.access = service, service.s, service.access
        self.Collection, self.Placement, self.Tag, self.State, self.Trash, self.Limit = (
            BIJobCollection, BIJobPlacement, BIJobTag, BIJobUserState, BIJobTrash, BIJobLimit)

    # ---- collections ------------------------------------------------------------------------------------------------
    def _collection(self, user_id, collection_id, minimum='view', action=None):
        from ..bi.access import BIPermissionDenied
        from ..bi.models import BIError
        row = self.s.get(self.Collection, collection_id)
        if row is None:
            raise JobNotFound('collection not found', path=str(collection_id))
        try:
            self.access.access.require(user_id, 'collection', 'bi-jobs', collection_id, minimum, action)
        except BIPermissionDenied as exc:
            from .errors import NotPermitted
            raise NotPermitted(str(exc)) from None
        except BIError:
            raise JobNotFound('collection not found', path=str(collection_id)) from None
        return row

    def _depth(self, parent_id) -> int:
        depth, seen = 0, set()
        while parent_id and parent_id not in seen:
            seen.add(parent_id)
            parent = self.s.get(self.Collection, parent_id)
            if parent is None:
                break
            depth += 1
            parent_id = parent.parent_id
        return depth

    def _check_name(self, user_id, parent_id, name, *, ignore=None):
        name = str(name or '').strip()
        if not name:
            raise BIJobError('a collection needs a name', path='name')
        if len(name) > 256:
            raise BIJobError('a collection name is at most 256 characters', path='name')
        q = self.s.query(self.Collection).filter_by(parent_id=parent_id)
        if any(r.id != ignore and r.name.casefold() == name.casefold() for r in q.all()):
            raise BIJobError('a collection of that name already exists here', path='name')      # AN-LIB-25
        return name

    @staticmethod
    def _present_collection(row, level):
        return {'collection_id': row.id, 'parent_id': row.parent_id, 'name': row.name, 'description': row.description,
                'owner_id': row.user_id, 'level': level}

    def collections(self, user_id) -> list[dict]:
        """Every collection the user may see, name-ordered; with the level they hold on each."""
        out = []
        for row, level, _own in self.access.access.visible(user_id, 'collection', 'bi-jobs'):
            out.append(self._present_collection(row, level))
        return out

    def create_collection(self, user_id, *, name, parent_id=None, description='') -> dict:
        if parent_id:
            self._collection(user_id, parent_id, 'edit', 'add collections to')
            if self._depth(parent_id) >= MAX_DEPTH:
                raise BIJobError(f'collections nest at most {MAX_DEPTH} deep', path='parent_id')
        name = self._check_name(user_id, parent_id or None, name)
        now = _now()
        row = self.Collection(id=str(uuid.uuid4()), user_id=user_id, parent_id=parent_id or None, name=name,
                              description=str(description or ''), created_at=now, updated_at=now)
        self.s.add(row)
        self.s.commit()
        return self._present_collection(row, 'manage')

    def rename_collection(self, user_id, collection_id, name) -> dict:
        row = self._collection(user_id, collection_id, 'edit', 'rename')
        row.name = self._check_name(user_id, row.parent_id, name, ignore=row.id)
        row.updated_at = _now()
        self.s.commit()
        return self._present_collection(row, self.access.access.level(user_id, 'collection', 'bi-jobs', row.id))

    def move_collection(self, user_id, collection_id, parent_id) -> dict:
        row = self._collection(user_id, collection_id, 'edit', 'move')
        if parent_id:
            self._collection(user_id, parent_id, 'edit', 'move collections into')
            cursor, seen = parent_id, set()
            while cursor and cursor not in seen:                      # no move into itself or a descendant
                if cursor == collection_id:
                    raise BIJobError('a collection cannot move into itself or a collection inside it', path='parent_id')
                seen.add(cursor)
                nxt = self.s.get(self.Collection, cursor)
                cursor = nxt.parent_id if nxt else None
            if self._depth(parent_id) + self._height(collection_id) > MAX_DEPTH:
                raise BIJobError(f'collections nest at most {MAX_DEPTH} deep', path='parent_id')
        row.name = self._check_name(user_id, parent_id or None, row.name, ignore=row.id)
        row.parent_id = parent_id or None
        row.updated_at = _now()
        self.s.commit()
        return self._present_collection(row, self.access.access.level(user_id, 'collection', 'bi-jobs', row.id))

    def _height(self, collection_id) -> int:
        kids = [r.id for r in self.s.query(self.Collection).filter_by(parent_id=collection_id).all()]
        return 1 + max((self._height(k) for k in kids), default=0)

    def delete_collection(self, user_id, collection_id) -> None:
        """Delete an empty collection (no jobs, no sub-collections) with manage access."""
        row = self._collection(user_id, collection_id, 'manage', 'delete')
        if self.s.query(self.Collection).filter_by(parent_id=collection_id).count() or \
                self.s.query(self.Placement).filter_by(collection_id=collection_id).count():
            raise BIJobError('empty the collection before deleting it', path=collection_id)
        self.s.delete(row)
        self.s.commit()
        self.access.access.purge('collection', collection_id)

    # ---- placing, renaming, duplicating -----------------------------------------------------------------------------
    def move_job(self, user_id, job_id, collection_id) -> dict:
        """File a job in a collection (or at the root).  Never changes the job's revision, so a frozen job may move."""
        self.svc._row(user_id, job_id, 'edit', 'move')
        if collection_id:
            self._collection(user_id, collection_id, 'edit', 'add jobs to')
        placement = self.s.get(self.Placement, job_id)
        if placement is None:
            self.s.add(self.Placement(job_id=job_id, collection_id=collection_id or None))
        else:
            placement.collection_id = collection_id or None
        self.s.commit()
        return {'job_id': job_id, 'collection_id': collection_id or None}

    def placement(self, job_id):
        row = self.s.get(self.Placement, job_id)
        return row.collection_id if row else None

    def rename_job(self, user_id, job_id, name) -> dict:
        """A job's name is part of the job: a frozen job is renamed by a new revision, not here.  The Git path follows the id."""
        row = self.svc._row(user_id, job_id, 'edit', 'rename')
        if row.status == st.APPROVED:
            raise JobFrozen('an approved job is frozen: make a new revision to rename it', path=job_id)
        return self.svc.update(user_id, job_id, {'name': name})

    def duplicate_job(self, user_id, job_id, name=None) -> dict:
        """A copy owned by the caller: new id, status WIP, no approval, no deprecation, empty caches, same connections."""
        row = self.svc._row(user_id, job_id, 'edit', 'duplicate')
        model = json.loads(row.model_json or '{}')
        model.pop('approval', None)
        now = _now()
        copy = self.svc.Job(id=str(uuid.uuid4()), user_id=user_id, type=row.type, name=(str(name).strip() if name else f'{row.name} (copy)')[:256],
                            description=row.description, status=st.WIP, revision=1, project_ref=None, collection='', language=row.language,
                            run_as_mode='current_user', run_as_account_ref=None, created_at=now, updated_at=now, version=1,
                            model_json=json.dumps(model, sort_keys=True, default=str))
        self.s.add(copy)
        for c in self.s.query(self.svc.Conn).filter_by(job_id=job_id).all():
            self.s.add(self.svc.Conn(id=str(uuid.uuid4()), job_id=copy.id, connection_ref=c.connection_ref, server_id=c.server_id,
                                     database_target_id=c.database_target_id, label=c.label, engine=c.engine,
                                     account_name=c.account_name, database_name=c.database_name))
        for t in self.s.query(self.Tag).filter_by(job_id=job_id).all():
            self.s.add(self.Tag(job_id=copy.id, tag=t.tag))
        self.s.commit()
        return self.svc.get(user_id, copy.id)

    # ---- tags -------------------------------------------------------------------------------------------------------
    @staticmethod
    def _tag(tag) -> str:
        tag = ' '.join(str(tag or '').split())
        if not tag or len(tag) > MAX_TAG:
            raise BIJobError(f'a tag is 1 to {MAX_TAG} characters', path='tag')
        return tag

    def add_tag(self, user_id, job_id, tag) -> list[str]:
        self.svc._row(user_id, job_id, 'edit', 'tag')
        tag = self._tag(tag)
        have = [t.tag for t in self.s.query(self.Tag).filter_by(job_id=job_id).all()]
        if tag.casefold() in {t.casefold() for t in have}:
            return sorted(have)
        if len(have) >= MAX_TAGS:
            raise BIJobError(f'a job has at most {MAX_TAGS} tags', path='tag')
        self.s.add(self.Tag(job_id=job_id, tag=tag))
        self.s.commit()
        return sorted(have + [tag])

    def remove_tag(self, user_id, job_id, tag) -> list[str]:
        self.svc._row(user_id, job_id, 'edit', 'untag')
        self.s.query(self.Tag).filter_by(job_id=job_id, tag=str(tag)).delete()
        self.s.commit()
        return self.svc._tags(job_id)

    def tag_counts(self, user_id) -> list[dict]:
        """Every tag on the jobs the user may see, with how many."""
        visible = set(self.access.visible_ids(user_id))
        counts: dict[str, int] = {}
        for t in self.s.query(self.Tag).all():
            if t.job_id in visible:
                counts[t.tag] = counts.get(t.tag, 0) + 1
        return [{'tag': k, 'count': v} for k, v in sorted(counts.items())]

    def rename_tag(self, user_id, old, new) -> int:
        """Rename a tag on the jobs the user may edit; returns how many jobs changed."""
        old, new = str(old), self._tag(new)
        changed = 0
        for t in self.s.query(self.Tag).filter_by(tag=old).all():
            if self.access.rank(user_id, t.job_id) < 2:
                continue
            self.s.delete(t)
            if not self.s.get(self.Tag, (t.job_id, new)):
                self.s.add(self.Tag(job_id=t.job_id, tag=new))
            changed += 1
        self.s.commit()
        return changed

    def delete_tag(self, user_id, tag) -> int:
        """Remove a tag from every job the user may edit; returns how many jobs changed."""
        changed = 0
        for t in self.s.query(self.Tag).filter_by(tag=str(tag)).all():
            if self.access.rank(user_id, t.job_id) >= 2:
                self.s.delete(t)
                changed += 1
        self.s.commit()
        return changed

    # ---- pin, bookmark, recents -------------------------------------------------------------------------------------
    def _state(self, user_id, job_id):
        row = self.s.get(self.State, (user_id, job_id))
        if row is None:
            row = self.State(user_id=user_id, job_id=job_id, pinned=False, bookmarked=False)
            self.s.add(row)
        return row

    def set_flag(self, user_id, job_id, flag, on) -> dict:
        """Pin or bookmark, for this user only.  A viewer may do both: they write nothing on the job."""
        if flag not in ('pinned', 'bookmarked'):
            raise BIJobError('flag is pinned or bookmarked', path='flag')
        self.svc._row(user_id, job_id, 'view')
        row = self._state(user_id, job_id)
        setattr(row, flag, bool(on))
        self.s.commit()
        return {'job_id': job_id, 'pinned': row.pinned, 'bookmarked': row.bookmarked}

    def opened(self, user_id, job_id) -> None:
        self.svc._row(user_id, job_id, 'view')
        self._state(user_id, job_id).last_opened_at = _now()
        self.s.commit()

    def user_states(self, user_id) -> dict:
        return {r.job_id: {'pinned': r.pinned, 'bookmarked': r.bookmarked,
                           'last_opened_at': r.last_opened_at.isoformat() if r.last_opened_at else None}
                for r in self.s.query(self.State).filter_by(user_id=user_id).all()}

    def recents(self, user_id, limit=RECENT_LIMIT) -> list[str]:
        """Job ids the user opened last, newest first, only those they can still see."""
        visible = set(self.access.visible_ids(user_id))
        rows = [r for r in self.s.query(self.State).filter_by(user_id=user_id).all() if r.last_opened_at and r.job_id in visible]
        rows.sort(key=lambda r: r.last_opened_at, reverse=True)
        return [r.job_id for r in rows[:limit]]

    # ---- the library list -------------------------------------------------------------------------------------------
    def items(self, user_id, *, text='', tag=None, bookmarked=False, collection_id=None, include_archived=True, sort='edited') -> list[dict]:
        """Jobs for the library list: each with its collection, tags, level, owner flag and the user's pin and bookmark.
        Search is an AND of words over name, description and tags; pinned jobs always come first."""
        states = self.user_states(user_id)
        placed = {p.job_id: p.collection_id for p in self.s.query(self.Placement).all()}
        words = [w.casefold() for w in str(text or '').split()]
        out = []
        for job in self.svc.list(user_id, include_deprecated=include_archived):
            job['collection_id'] = placed.get(job['job_id'])
            state = states.get(job['job_id'], {})
            job['pinned'], job['bookmarked'] = bool(state.get('pinned')), bool(state.get('bookmarked'))
            haystack = ' '.join([job['name'], job['description'], *job['tags']]).casefold()
            if words and not all(w in haystack for w in words):
                continue
            if tag and tag not in job['tags']:
                continue
            if bookmarked and not job['bookmarked']:
                continue
            if collection_id is not None and (job['collection_id'] or '') != collection_id:
                continue
            out.append(job)
        key = {'title': lambda j: j['name'].casefold(), 'kind': lambda j: (j['type'], j['name'].casefold())}.get(sort)
        if key:
            out.sort(key=key)
        else:
            out.sort(key=lambda j: j['updated_at'], reverse=True)
        out.sort(key=lambda j: not j['pinned'])                     # stable: pinned first, order kept inside each group
        return out

    # ---- trash ------------------------------------------------------------------------------------------------------
    def trash_limit(self, user_id) -> int:
        row = self.s.get(self.Limit, user_id)
        return int(row.trash_bytes) if row else DEFAULT_TRASH_BYTES

    def set_trash_limit(self, user_id, bytes_) -> int:
        if isinstance(bytes_, bool) or not isinstance(bytes_, int) or bytes_ < 0:
            raise BIJobError('the trash allowance is a number of bytes of 0 or more', path='trash_bytes')
        row = self.s.get(self.Limit, user_id)
        if row is None:
            self.s.add(self.Limit(user_id=user_id, trash_bytes=bytes_))
        else:
            row.trash_bytes = bytes_
        self.s.commit()
        return bytes_

    def trash_used(self, user_id) -> int:
        owned = {r.id for r in self.s.query(self.svc.Job).filter_by(user_id=user_id).all()}
        return sum(t.size_bytes for t in self.s.query(self.Trash).all() if t.job_id in owned)

    def trash(self, user_id, job_id) -> dict:
        """Move a job to the trash (manage, and never an approved job).  A job over the allowance is refused, never purged on a timer."""
        row = self.svc._row(user_id, job_id, 'manage', 'delete')
        if row.status == st.APPROVED:
            raise JobFrozen('an approved job is archived through its deprecation, not trashed', path=job_id)
        if self.s.get(self.Trash, job_id):
            return {'job_id': job_id, 'trashed': True}
        size = len((row.model_json or '').encode('utf-8'))
        if self.trash_used(row.user_id) + size > self.trash_limit(row.user_id):
            raise JobFrozen('the trash allowance is used up: empty the trash or raise the allowance', path=job_id)   # 409
        self.s.add(self.Trash(job_id=job_id, trashed_by=user_id, trashed_at=_now(), size_bytes=size))
        self.s.commit()
        return {'job_id': job_id, 'trashed': True, 'size_bytes': size}

    def restore(self, user_id, job_id) -> dict:
        self.svc._row(user_id, job_id, 'manage', 'restore')
        self.s.query(self.Trash).filter_by(job_id=job_id).delete()
        self.s.commit()
        return {'job_id': job_id, 'trashed': False}

    def trashed(self, user_id) -> list[dict]:
        return self.svc.list(user_id, trashed=True)

    def delete_permanently(self, user_id, job_id, confirm) -> None:
        """Delete a trashed job for good; the caller types the job's exact name."""
        row = self.svc._row(user_id, job_id, 'manage', 'delete')
        if not self.s.get(self.Trash, job_id):
            raise BIJobError('only a job in the trash is deleted permanently', path=job_id)
        if confirm != row.name:
            raise BIJobError('type the exact name of the job to delete it permanently', path='confirm')
        self.svc.delete(user_id, job_id)

    def empty_trash(self, user_id, confirm) -> int:
        if confirm != EMPTY_WORD:
            raise BIJobError(f'type {EMPTY_WORD} to empty the trash', path='confirm')
        gone = 0
        for job in self.trashed(user_id):
            self.svc.delete(user_id, job['job_id'])
            gone += 1
        return gone
