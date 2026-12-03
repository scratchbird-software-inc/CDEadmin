##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2026, The ScratchBird Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Publication of a job's dashboard to the dashboard server, and its devices (docs/ANALYTICS_MODULE.md AN-DASH-10, AN-DLV-12, AN-DLV-13).

The dashboard server is a display-only viewer mode of this process (owner decision 2026-11-10): a device shows a picture of a dashboard, refreshes it, and can do
nothing else.  Rules this module keeps:

* **Off until a person switches it on.**  A publication is created disabled; only a human with manage access enables it; an agent never can; the server
  setting ``CDEADMIN_BI_DASHBOARD_SERVER_ENABLED`` is off by default; changing what is shown switches it off again.
* **A publishing identity, chosen at publication.**  The publication runs as the person who published it, through their open connections, and says so.  A
  service account is beta (AN-JOB-04) and is refused with that reason; no one can publish "as" another person.
* **Device tokens are opaque and hashed.**  Only the SHA-256 of a token is stored; the token is shown once, when it is made, and has an expiry.  A device can be revoked
  at once.
* **A device can only narrow.**  A publication may fix filters; a device may add filters on other columns, never change or remove the publication's, and a viewer
  of a device passes no filter at all.  If the publication later fixes a column that a device also fixed, the publication's value wins.
* **The publisher's rights are live.**  If the publisher loses manage access, or the dashboard is removed, the publication turns itself off.
* Row, column and domain security are not applied: they wait for SBsql (owner decision 2026-12-02).
"""

from __future__ import annotations

import hashlib
import hmac
import json
import secrets
import uuid
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from typing import Any, Callable, Mapping

from ..bi.embeds import EmbedDenied, EmbedRateLimited, TokenBuckets
from ..bi.models import BIError
from .embeds import render_target
from .errors import BIJobError, NotPermitted
from .runner import find, scoped_job
from .service import JobConflict, JobNotFound

DEFAULTS = {'enabled': False, 'max_devices': 50, 'max_device_days': 365, 'ip_rate': (240, 4.0), 'device_rate': (120, 2.0), 'max_rows': 2000, 'max_per_user': 25}
TOKEN_PREFIX = 'srdt_'
THEMES = ('auto', 'light', 'dark')
MAX_FILTERS = 16
MIN_REFRESH, MAX_REFRESH = 10, 3600
REVIEWED = ('dashboard', 'fixed_filters', 'theme', 'show_title', 'border')       # a change here switches the publication off


def _naive(moment: datetime) -> datetime:
    return moment.astimezone(timezone.utc).replace(tzinfo=None) if moment.tzinfo else moment


def _iso(moment: datetime | None) -> str | None:
    return moment.replace(microsecond=0).isoformat() + 'Z' if moment else None


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode('utf-8')).hexdigest()


def _filters(raw: Any, path: str) -> dict:
    if raw in (None, ''):
        return {}
    if not isinstance(raw, Mapping) or len(raw) > MAX_FILTERS:
        raise BIJobError(f'filters are an object of column and value, at most {MAX_FILTERS}', path=path)
    out = {}
    for key, value in raw.items():
        if not isinstance(key, str) or not key or len(key) > 128 or isinstance(value, (dict,)) or (isinstance(value, list) and len(value) > 100):
            raise BIJobError('a filter is a column and a value or a short list of values', path=path)
        out[key] = value
    return out


def normalize_publication(raw: Any, job: Mapping) -> dict:
    """Validate a publication against its job.  ``{name, dashboard, refresh_seconds, theme, show_title, border, fixed_filters}``."""
    if not isinstance(raw, Mapping):
        raise BIJobError('a publication must be an object', path='publication')
    identity = raw.get('identity', 'me')
    if identity != 'me':
        raise BIJobError('a publication runs as the person who publishes it; a service account is beta (AN-JOB-04) and nobody can publish as another person', path='publication.identity')
    name = str(raw.get('name') or '').strip()
    if not name or len(name) > 256:
        raise BIJobError('a publication needs a name of at most 256 characters', path='publication.name')
    dashboard = str(raw.get('dashboard') or '')
    find(job.get('dashboards') or [], dashboard, 'dashboard')
    refresh = raw.get('refresh_seconds', 60)
    if isinstance(refresh, bool) or not isinstance(refresh, int) or not (MIN_REFRESH <= refresh <= MAX_REFRESH):
        raise BIJobError(f'refresh_seconds is {MIN_REFRESH} to {MAX_REFRESH}', path='publication.refresh_seconds')
    theme = raw.get('theme', 'auto')
    if theme not in THEMES:
        raise BIJobError('theme is auto, light or dark', path='publication.theme')
    return {'name': name, 'dashboard': dashboard, 'refresh_seconds': refresh, 'theme': theme, 'show_title': bool(raw.get('show_title', True)),
            'border': bool(raw.get('border', True)), 'fixed_filters': _filters(raw.get('fixed_filters'), 'publication.fixed_filters')}


class JobPublicationService:
    """Create, review and serve publications and their devices.  ``read_rows_for(user_id)`` gives the rows reader of a run as the publisher."""

    def __init__(self, session, jobs, access, read_rows_for: Callable[[int], Callable], *, clock: Callable[[], datetime] | None = None, config: Mapping | None = None,
                 limiters: tuple | None = None):
        from pgadmin.model import BIJobDevice, BIJobPublication
        self.s, self.jobs, self.access, self.read_rows_for = session, jobs, access, read_rows_for
        self.clock = clock or (lambda: datetime.now(timezone.utc))
        self.config = {**DEFAULTS, **(config or {})}
        self.m = SimpleNamespace(pub=BIJobPublication, dev=BIJobDevice)
        self._ip, self._device = limiters or (TokenBuckets(*self.config['ip_rate']), TokenBuckets(*self.config['device_rate']))

    # -- helpers -----------------------------------------------------------------------------------------------------------------------
    @property
    def available(self) -> bool:
        return bool(self.config['enabled'])

    def _now(self) -> datetime:
        return _naive(self.clock())

    def _row(self, publication_id: str):
        row = self.s.get(self.m.pub, publication_id) if isinstance(publication_id, str) else None
        if row is None:
            raise JobNotFound('publication not found', path=str(publication_id))
        return row

    def _visible(self, user_id: int, publication_id: str, minimum: str = 'edit'):
        row = self._row(publication_id)
        level = self.access.level(user_id, row.job_id)
        if level is None or level == 'view':
            raise JobNotFound('publication not found', path=publication_id)
        if minimum == 'manage' and level != 'manage':
            raise NotPermitted('manage access to the job is required')
        return row

    def _require_job(self, user_id: int, job_id: str, minimum: str) -> dict:
        from ..bi.access import BIPermissionDenied
        try:
            self.access.require(user_id, job_id, minimum, 'publish')
        except BIPermissionDenied as exc:
            raise NotPermitted(str(exc)) from None
        except BIError:
            raise JobNotFound('job not found', path=str(job_id)) from None
        return self.jobs.get(user_id, job_id)

    def _state(self, publication_id: str, **values) -> None:
        self.s.query(self.m.pub).filter_by(id=publication_id).update(values, synchronize_session=False)
        self.s.commit()
        self.s.expire_all()

    def _name_free(self, job_id: str, name: str, own_id: str | None) -> None:
        for other in self.s.query(self.m.pub).filter_by(job_id=job_id).all():
            if other.id != own_id and other.name.casefold() == name.casefold():
                raise JobConflict('a publication with this name already exists on the job', path='publication.name')

    def _devices(self, publication_id: str) -> list:
        return self.s.query(self.m.dev).filter_by(publication_id=publication_id).order_by(self.m.dev.label).all()

    def _present(self, row, *, devices: bool = False) -> dict:
        definition = json.loads(row.definition)
        live = [d for d in self._devices(row.id) if d.revoked_at is None and d.expires_at > self._now()]
        out = {'id': row.id, 'job_id': row.job_id, 'name': row.name, 'dashboard': row.dashboard_name, 'status': row.status, 'disabled_reason': row.disabled_reason,
               'switch': {'by': row.switched_by, 'at': _iso(row.switched_at)}, 'publisher_id': row.publisher_id, 'definition': definition, 'devices': len(live),
               'revision': row.revision, 'available': self.available, 'page': f'/cdeadmin/kiosk/jobs/{row.id}', 'created_at': _iso(row.created_at),
               'updated_at': _iso(row.updated_at)}
        if devices:
            out['fleet'] = [self._present_device(d) for d in self._devices(row.id)]
        return out

    def _present_device(self, d) -> dict:
        state = 'revoked' if d.revoked_at else 'expired' if d.expires_at <= self._now() else 'active'
        return {'id': d.id, 'label': d.label, 'token_prefix': d.token_prefix, 'filters': json.loads(d.filters), 'expires_at': _iso(d.expires_at), 'state': state,
                'last_seen_at': _iso(d.last_seen_at), 'views': d.views, 'created_at': _iso(d.created_at)}

    # -- publications ------------------------------------------------------------------------------------------------------------------
    def catalog(self) -> dict:
        return {'available': self.available, 'themes': list(THEMES), 'refresh': [MIN_REFRESH, MAX_REFRESH], 'max_device_days': int(self.config['max_device_days']),
                'identity': 'the person who publishes it', 'reason': None if self.available else
                'The dashboard server is switched off on this server. Ask your administrator to turn it on.',
                'admin_setting': None if self.available else 'CDEADMIN_BI_DASHBOARD_SERVER_ENABLED'}

    def create(self, user_id: int, job_id: str, raw: Any) -> dict:
        job = self._require_job(user_id, job_id, 'edit')
        if not self.available:
            raise BIJobError('the dashboard server is not available on this server', path='publication')
        definition = normalize_publication(raw, job)
        self._name_free(job_id, definition['name'], None)
        if self.s.query(self.m.pub).filter_by(publisher_id=user_id).count() >= int(self.config['max_per_user']):
            raise BIJobError(f'at most {self.config["max_per_user"]} publications per user', path='publication')
        now = self._now()
        row = self.m.pub(id=str(uuid.uuid4()), job_id=job_id, publisher_id=user_id, name=definition['name'], dashboard_name=definition['dashboard'], status='disabled',
                         disabled_reason='new', revision=1, definition=json.dumps(definition, sort_keys=True), created_at=now, updated_at=now)
        self.s.add(row)
        self.s.commit()
        return self._present(row)

    def update(self, user_id: int, publication_id: str, expected_revision: int, raw: Any) -> dict:
        row = self._visible(user_id, publication_id)
        if row.revision != expected_revision:
            raise JobConflict('the publication changed since it was read', path=publication_id)
        job = self._require_job(user_id, row.job_id, 'edit')
        old = json.loads(row.definition)
        definition = normalize_publication(raw, job)
        self._name_free(row.job_id, definition['name'], row.id)
        values: dict[str, Any] = dict(name=definition['name'], dashboard_name=definition['dashboard'], definition=json.dumps(definition, sort_keys=True), revision=row.revision + 1,
                                      updated_at=self._now())
        if row.status == 'enabled' and any(old.get(k) != definition.get(k) for k in REVIEWED):
            values.update(status='disabled', disabled_reason='changed', switched_by=None, switched_at=None)
        self._state(row.id, **values)
        return self._present(self._row(publication_id))

    def get(self, user_id: int, publication_id: str) -> dict:
        return self._present(self._visible(user_id, publication_id), devices=True)

    def list(self, user_id: int, job_id: str) -> list[dict]:
        level = self.access.level(user_id, job_id)
        if level is None:
            raise JobNotFound('job not found', path=job_id)
        if level == 'view':
            return []
        return [self._present(r) for r in self.s.query(self.m.pub).filter_by(job_id=job_id).order_by(self.m.pub.name).all()]

    def delete(self, user_id: int, publication_id: str) -> dict:
        row = self._visible(user_id, publication_id, 'manage')
        self.s.delete(row)
        self.s.commit()
        return {'deleted': publication_id}

    def enable(self, user_id: int, publication_id: str, *, actor_kind: str = 'human') -> dict:
        """Turn the publication on.  A person with manage access only; the dashboard server must be on, and the publisher must still manage the job."""
        if actor_kind != 'human':
            raise NotPermitted('an agent cannot switch on an outward effect: a person reviews and approves it')
        row = self._visible(user_id, publication_id, 'manage')
        if not self.available:
            raise BIJobError('the dashboard server is not available on this server', path=publication_id)
        if self.access.level(row.publisher_id, row.job_id) != 'manage':
            raise BIJobError('the publisher does not manage the job: a publication runs as the person who published it, so publish it again as a person who manages the job', path=publication_id)
        self._state(row.id, status='enabled', disabled_reason=None, switched_by=user_id, switched_at=self._now())
        return self._present(self._row(publication_id))

    def disable(self, user_id: int, publication_id: str) -> dict:
        row = self._visible(user_id, publication_id, 'manage')
        self._state(row.id, status='disabled', disabled_reason='user', switched_by=user_id, switched_at=self._now())
        return self._present(self._row(publication_id))

    # -- devices -----------------------------------------------------------------------------------------------------------------------
    def mint_device(self, user_id: int, publication_id: str, label: str, days: int, filters: Any = None) -> dict:
        """A device token.  Shown once; only its hash is kept.  Its filters can only add to the publication's."""
        row = self._visible(user_id, publication_id, 'manage')
        label = str(label or '').strip()
        if not label or len(label) > 128:
            raise BIJobError('a device needs a label of at most 128 characters', path='label')
        if isinstance(days, bool) or not isinstance(days, int) or not (1 <= days <= int(self.config['max_device_days'])):
            raise BIJobError(f'a device token lives 1 to {self.config["max_device_days"]} days', path='days')
        extra = _filters(filters, 'filters')
        fixed = json.loads(row.definition)['fixed_filters']
        clash = sorted(set(extra) & set(fixed))
        if clash:
            raise BIJobError(f'the publication already fixes {", ".join(clash)}: a device can only add filters, never change them', path='filters')
        live = [d for d in self._devices(row.id) if d.revoked_at is None and d.expires_at > self._now()]
        if len(live) >= int(self.config['max_devices']):
            raise BIJobError(f'at most {self.config["max_devices"]} devices per publication', path='label')
        token = TOKEN_PREFIX + secrets.token_urlsafe(32)
        device = self.m.dev(id=str(uuid.uuid4()), publication_id=row.id, label=label, token_hash=hash_token(token), token_prefix=token[:len(TOKEN_PREFIX) + 4],
                            filters=json.dumps(extra, sort_keys=True), expires_at=self._now() + timedelta(days=days), created_by=user_id, created_at=self._now(), views=0)
        self.s.add(device)
        self.s.commit()
        return dict(self._present_device(device), token=token)                 # the token is in this answer only

    def revoke_device(self, user_id: int, publication_id: str, device_id: str) -> dict:
        row = self._visible(user_id, publication_id, 'manage')
        device = self.s.get(self.m.dev, device_id)
        if device is None or device.publication_id != row.id:
            raise JobNotFound('device not found', path=device_id)
        if device.revoked_at is None:
            device.revoked_at = self._now()
            self.s.commit()
        return self._present_device(device)

    # -- the public side ---------------------------------------------------------------------------------------------------------------
    def admit_ip(self, address: str) -> None:
        allowed, wait = self._ip.take(address or 'unknown')
        if not allowed:
            raise EmbedRateLimited(wait)

    def authenticate(self, token: str, publication_id: str) -> SimpleNamespace:
        """The device session, or :class:`EmbedDenied`.  Every failure is the same refusal to the caller; the code is for the log and the tests."""
        digest = hash_token(token if isinstance(token, str) and token.isascii() and len(token) <= 200 else '')
        device = self.s.query(self.m.dev).filter_by(token_hash=digest).first()
        known = device.token_hash if device is not None else '0' * 64
        if not hmac.compare_digest(known, digest) or device is None:
            raise EmbedDenied('unknown_device')
        row = self.s.get(self.m.pub, device.publication_id)
        if row is None or row.id != publication_id:
            raise EmbedDenied('unknown_device')
        if device.revoked_at is not None:
            raise EmbedDenied('revoked')
        if device.expires_at <= self._now():
            raise EmbedDenied('expired')
        if not self.available or row.status != 'enabled':
            raise EmbedDenied('disabled')
        allowed, wait = self._device.take(device.id)
        if not allowed:
            raise EmbedRateLimited(wait)
        reason = None
        if self.access.level(row.publisher_id, row.job_id) != 'manage':
            reason = 'publisher_lost_access'
        else:
            try:
                find(self.jobs.get(row.publisher_id, row.job_id).get('dashboards') or [], row.dashboard_name, 'dashboard')
            except (JobNotFound, NotPermitted):
                reason = 'dashboard_missing'
        if reason:
            self._state(row.id, status='disabled', disabled_reason=reason)
            raise EmbedDenied(reason)
        return SimpleNamespace(row=row, device=device, definition=json.loads(row.definition), filters=json.loads(device.filters))

    def effective_filters(self, session: SimpleNamespace) -> dict:
        """The device's filters, then the publication's over them: a publication's fixed value always wins, so a device can only narrow."""
        return {**session.filters, **session.definition['fixed_filters']}

    def view(self, session: SimpleNamespace) -> dict:
        """The picture of the dashboard for a device: ``{svg, title, stale, refresh}``.  A display-only view; no rows, no names of columns."""
        row, definition = session.row, session.definition
        job = scoped_job(self.jobs.get(row.publisher_id, row.job_id), row.publisher_id)
        try:
            out = render_target(job, 'dashboard', row.dashboard_name, self.effective_filters(session), self.read_rows_for(row.publisher_id), show_title=definition['show_title'],
                                border=definition['border'], theme=definition['theme'], max_rows=int(self.config['max_rows']))
        except Exception as exc:
            raise EmbedDenied('run_failed') from exc
        device = session.device
        device.last_seen_at, device.views = self._now(), (device.views or 0) + 1
        self.s.commit()
        return {'svg': out['svg'], 'title': out['title'], 'stale': out['stale'], 'refresh': definition['refresh_seconds']}


__all__ = ['JobPublicationService', 'normalize_publication', 'hash_token', 'DEFAULTS', 'TOKEN_PREFIX']
