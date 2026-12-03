##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Job status workflow (docs/ANALYTICS_JOB_MODEL.md section 8, approved 2026-12-01).

The job statuses are WIP, DRAFT, PENDING and APPROVED.  They are stored in the DDN as the four canonical DDN statuses
(WIP = Draft, DRAFT = In-progress, PENDING = In-review, APPROVED = Accepted), so DDN's own meaning is unchanged and only
the label differs.  DEPRECATED is not a job status: it is recorded in the project, with a pointer to the replacement or
to the archive (``Deprecation``).

An approved job is frozen.  It is never edited and never returned to an earlier status; a new revision is made from it
and starts at WIP.  Who may make a change is policy (the Common Store's setup, or everything for a single local user);
this module only knows which transitions exist and asks a ``Policy`` whether the user may make them.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Mapping

WIP = 'WIP'
DRAFT = 'DRAFT'
PENDING = 'PENDING'
APPROVED = 'APPROVED'
JOB_STATUSES = (WIP, DRAFT, PENDING, APPROVED)

#: Stored form: the DDN's own status names.
DDN_STATUS = {WIP: 'draft', DRAFT: 'in_progress', PENDING: 'in_review', APPROVED: 'accepted'}
_FROM_DDN = {value: key for key, value in DDN_STATUS.items()}

#: Moves that exist.  APPROVED has none: it is frozen (a revision is made instead).
TRANSITIONS = {
    WIP: (DRAFT,),
    DRAFT: (WIP, PENDING),
    PENDING: (DRAFT, APPROVED),
    APPROVED: (),
}

DEPRECATION_TARGETS = ('replacement', 'archive')


class StatusError(ValueError):
    """A status move is not allowed."""


def to_ddn(status: str) -> str:
    if status not in DDN_STATUS:
        raise StatusError(f'Unknown job status {status!r}')
    return DDN_STATUS[status]


def from_ddn(ddn_status: str) -> str:
    try:
        return _FROM_DDN[ddn_status]
    except KeyError:
        raise StatusError(f'Unknown DDN status {ddn_status!r}') from None


class Policy:
    """Who may make which change.  The default allows everything: a single local user with no Common Store."""

    def allows(self, user, action: str, job: Mapping) -> bool:  # noqa: ARG002
        return True


class DenyPolicy(Policy):
    def __init__(self, denied=()):
        self.denied = set(denied)

    def allows(self, user, action, job):
        return action not in self.denied


@dataclass(frozen=True)
class Check:
    name: str
    ok: bool
    severity: str = 'error'      # 'error' blocks the move; 'warning' does not
    detail: str = ''


def move_action(current: str, target: str) -> str:
    return f'status:{current}->{target}'


def can_move(current: str, target: str) -> bool:
    return target in TRANSITIONS.get(current, ())


def move(job: Mapping, target: str, *, user=None, policy: Policy | None = None,
         checks: Callable[[Mapping], list[Check]] | None = None) -> str:
    """Validate a status move and return the new status.  The caller stores it; this changes nothing."""
    current = job.get('status')
    if current not in JOB_STATUSES or target not in JOB_STATUSES:
        raise StatusError(f'Unknown job status: {current!r} to {target!r}')
    if current == APPROVED:
        raise StatusError('An approved job is frozen: make a new revision instead')
    if not can_move(current, target):
        raise StatusError(f'A job cannot move from {current} to {target}')
    if not (policy or Policy()).allows(user, move_action(current, target), job):
        raise StatusError(f'Policy does not allow {current} to {target}')
    if target in (PENDING, APPROVED) and checks is not None:
        failed = [c for c in checks(job) if not c.ok and c.severity == 'error']
        if failed:
            raise StatusError('Checks failed: ' + '; '.join(c.name for c in failed))
    return target


def new_revision(job: Mapping, *, user=None, policy: Policy | None = None) -> dict:
    """The fields of a new revision made from an approved job: it starts at WIP and points at its source."""
    if job.get('status') != APPROVED:
        raise StatusError('Only an approved job has revisions made from it')
    if not (policy or Policy()).allows(user, 'revision:new', job):
        raise StatusError('Policy does not allow a new revision')
    return {
        'status': WIP,
        'revision': int(job.get('revision') or 1) + 1,
        'revision_of': {'job_id': job['job_id'], 'revision': int(job.get('revision') or 1)},
    }


@dataclass(frozen=True)
class Deprecation:
    """The project's record that an approved job is retired (never stored in the job's DDN)."""
    job_id: str
    revision: int
    target_kind: str                 # 'replacement' or 'archive'
    replacement_job_id: str | None = None
    replacement_revision: int | None = None
    reason: str = ''

    def __post_init__(self):
        if self.target_kind not in DEPRECATION_TARGETS:
            raise StatusError(f'Deprecation target must be one of {DEPRECATION_TARGETS}')
        if self.target_kind == 'replacement' and not self.replacement_job_id:
            raise StatusError('A deprecation with a replacement needs the replacement job')
        if self.target_kind == 'archive' and self.replacement_job_id:
            raise StatusError('An archived job has no replacement')


def propose_deprecation(approved_revision: Mapping) -> Deprecation | None:
    """On approval of a revision the project proposes deprecating the job it was copied from; a user confirms."""
    source = approved_revision.get('revision_of')
    if approved_revision.get('status') != APPROVED or not source:
        return None
    return Deprecation(job_id=source['job_id'], revision=int(source['revision']), target_kind='replacement',
                       replacement_job_id=approved_revision['job_id'], replacement_revision=int(approved_revision.get('revision') or 1),
                       reason='Replaced by a newer approved revision')
