##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2026, The ScratchBird Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Signed embeds of a job's display or dashboard (docs/ANALYTICS_MODULE.md AN-DLV-08 to AN-DLV-10, AN-DLV-13, AD-5).

The token, claim, key-ring, rate-limit and embed-definition code is the earlier module's, reused unchanged (``bi.embed_tokens``, ``bi.embed_models``,
``bi.embeds.TokenBuckets``, ``report_scheduler.crypto``).  New here: the embed belongs to a job, runs through the shared result pipeline as the owner
(``runner.display_table``: result policy first), and answers with a picture drawn on the host (``embed_render``), never with data or a script.

Rules this module keeps:

* **No public links.**  Every request carries a signed, short-lived token; the server switch (``CDEADMIN_BI_EMBED_ENABLED``) is off by default; an embed is
  created disabled and only a person with manage access enables it (an agent cannot); an embed with no allowed origin cannot be enabled.
* **Nothing is revealed before the signature verifies.**  Every failure to a caller is the same refusal; the reason is for the log and the tests.
* **The owner's rights are live.**  If the owner loses manage access to the job, or the target is removed, the embed turns itself off.
* **Downloads** need three things: the server setting, the embed's own switch and the display's result policy.
"""

from __future__ import annotations

import json
import secrets
import uuid
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from typing import Any, Callable, Mapping

from ..bi import embed_tokens as tokens
from ..bi.embed_models import MODES, claim_requirements, frame_ancestors, parameter_modes, validate_embed
from ..bi.embed_tokens import EmbedTokenError
from ..bi.embeds import EmbedDenied, EmbedRateLimited, TokenBuckets, _PLACEHOLDER
from ..bi.models import BIError
from .display import RESULT_FORMATS, export_result
from .embed_render import card_svg, dashboard_svg
from .errors import BIJobError, NotPermitted
from .runner import display_table, find, scoped_job
from .service import JobConflict, JobNotFound

DEFAULTS = {
    'enabled': False,            # the server switch: embeds do nothing until the administrator turns them on
    'allow_downloads': False,
    'max_token_lifetime': 3600,
    'clock_skew': 15,
    'max_page_size': 200,
    'max_rows': 5000,
    'max_embeds_per_user': 25,
    'ip_rate': (120, 2.0),       # burst, tokens per second
    'embed_rate': (300, 10.0),
    'preview_seconds': 120,
    'mint_max_seconds': 3600,
}
KEY_SCHEMA = 'cdeadmin.bi-job-embed-key.v1'
MAX_DASHBOARD_CARDS = 12
REVIEWED = ('target', 'parameters', 'claims', 'origins', 'display', 'max_token_lifetime_seconds', 'require_jti')    # a change here switches the embed off
STATS_DAYS = 30


def _naive(moment: datetime) -> datetime:
    return moment.astimezone(timezone.utc).replace(tzinfo=None) if moment.tzinfo else moment


def _iso(moment: datetime | None) -> str | None:
    return moment.replace(microsecond=0).isoformat() + 'Z' if moment else None


def normalize_embed(raw: Any, job: Mapping, caps: Mapping) -> dict:
    """Validate an embed definition against its job.  The rules of origins, parameters, claims, lifetime and display are the earlier module's."""
    if not isinstance(raw, Mapping):
        raise BIJobError('an embed must be an object', path='embed')
    target = raw.get('target')
    if not isinstance(target, Mapping) or target.get('kind') not in ('display', 'dashboard') or not str(target.get('name') or ''):
        raise BIJobError('target must name a display or a dashboard of the job', path='embed.target')
    target = {'kind': target['kind'], 'name': str(target['name'])}
    if target['kind'] == 'display':
        find(job['displays'], target['name'], 'display')
    else:
        find(job.get('dashboards') or [], target['name'], 'dashboard')
    try:
        out = validate_embed(dict(raw, resource={'type': 'dashboard', 'id': str(job['job_id'])[:36]}), caps=caps)
    except BIError as exc:
        raise BIJobError(str(exc), path='embed') from None
    del out['resource']
    out['target'] = target
    out.pop('page_size', None)
    return out


def display_widget(job: Mapping, display: Mapping, filters: Mapping, reader, max_rows: int) -> dict:
    """The widget of one display (the card the picture draws) and its table, under the result policy and the filters."""
    from pgadmin.cdeadmin.design_store.studio_scene_engine import compile_studio_scene
    from .display import viewer_ddn
    capped = dict(display, row_limit=min(display.get('row_limit', max_rows), max_rows))
    table = display_table(reader, job, capped, filters)
    widget = compile_studio_scene(viewer_ddn(capped, table['columns'], table['rows']), view_id=None)['widgets'][0]
    if widget.get('widget_kind') == 'data_grid':                       # a table display: the header row, then the rows
        widget = {'chart_type': 'table', 'rows': [list(widget.get('headers') or table['columns'])] + [list(r) for r in widget.get('rows') or []],
                  'settings': widget.get('settings')}
    return {'widget': widget, 'table': table}


def render_target(job: Mapping, target_kind: str, target_name: str, filters: Mapping, reader, *, show_title: bool = True, border: bool = True, theme: str = 'auto',
                  max_rows: int = 1000, width: float | None = None, height: float | None = None) -> dict:
    """The picture of a display or a dashboard of ``job`` (already scoped to the user it runs as): ``{svg, title, rows, stale}``.  Shared by embeds and publications."""
    theme = 'light' if theme == 'auto' else theme
    if target_kind == 'display':
        display = find(job['displays'], target_name, 'display')
        made = display_widget(job, display, filters, reader, max_rows)
        w = made['widget']
        svg = card_svg(display['name'] if show_title else '', w['chart_type'], w['rows'], w.get('settings'), width=width or 960.0, height=height or 540.0, theme=theme,
                       show_title=show_title, border=border)
        return {'svg': svg, 'title': display['name'], 'rows': made['table']['row_count'], 'stale': made['table']['stale']}
    board = find(job.get('dashboards') or [], target_name, 'dashboard')
    cards, stale, total = [], False, 0
    for card in (board.get('cards') or [])[:MAX_DASHBOARD_CARDS]:
        base = {'x': card.get('x', 0), 'y': card.get('y', 0), 'w': card.get('w', 12), 'h': card.get('h', 8), 'title': card.get('title') or card.get('display') or ''}
        if card.get('kind') == 'text':
            cards.append(dict(base, kind='text', markdown=card.get('text') or ''))
            continue
        if card.get('kind') != 'display' or not card.get('display'):
            continue
        display = find(job['displays'], card['display'], 'display')
        made = display_widget(job, display, filters, reader, max_rows)
        stale, total = stale or made['table']['stale'], total + made['table']['row_count']
        w = made['widget']
        cards.append(dict(base, kind='display', title=base['title'] if card.get('title') else display['name'], chart_type=w['chart_type'], rows=w['rows'], settings=w.get('settings')))
    return {'svg': dashboard_svg(board['name'], cards, theme, show_title, border), 'title': board['name'], 'rows': total, 'stale': stale}


class _Session(SimpleNamespace):
    """What a verified token grants for one request."""


class JobEmbedService:
    """Create, review and serve the signed embeds of jobs.

    ``key_ring`` is the worker key ring (secrets are stored encrypted under it); ``read_rows_for(user_id)`` gives the rows reader of a run as the owner.
    """

    def __init__(self, session, jobs, access, key_ring, read_rows_for: Callable[[int], Callable], *, clock: Callable[[], datetime] | None = None,
                 config: Mapping | None = None, limiters: tuple | None = None):
        from pgadmin.model import BIJobEmbed, BIJobEmbedDay, BIJobEmbedJti, BIJobEmbedKey
        self.s, self.jobs, self.access, self.key_ring = session, jobs, access, key_ring
        self.read_rows_for = read_rows_for
        self.clock = clock or (lambda: datetime.now(timezone.utc))
        self.config = {**DEFAULTS, **(config or {})}
        self.m = SimpleNamespace(embed=BIJobEmbed, key=BIJobEmbedKey, jti=BIJobEmbedJti, day=BIJobEmbedDay)
        # the budgets live as long as the process, not the request: the caller passes the same pair every time
        self._ip, self._embed = limiters or (TokenBuckets(*self.config['ip_rate']), TokenBuckets(*self.config['embed_rate']))

    # -- helpers -----------------------------------------------------------------------------------------------------------------------
    @property
    def available(self) -> bool:
        return bool(self.config['enabled'] and self.key_ring is not None and self.key_ring.available)

    def _now(self) -> datetime:
        return _naive(self.clock())

    def _epoch(self) -> int:
        return int(self.clock().timestamp())

    @property
    def caps(self) -> dict:
        return {'max_token_lifetime': int(self.config['max_token_lifetime']), 'max_page_size': int(self.config['max_page_size']), 'max_rows': int(self.config['max_rows'])}

    def _row(self, embed_id: str):
        row = self.s.get(self.m.embed, embed_id) if isinstance(embed_id, str) else None
        if row is None:
            raise JobNotFound('embed not found', path=str(embed_id))
        return row

    def _visible(self, user_id: int, embed_id: str, minimum: str = 'edit'):
        """The row if the caller may see it: no view access looks like a missing embed; an embed needs edit access to the job to be read or changed."""
        row = self._row(embed_id)
        level = self.access.level(user_id, row.job_id)
        if level is None or (level == 'view' and row.user_id != user_id):
            raise JobNotFound('embed not found', path=embed_id)
        if level == 'view' or (minimum == 'manage' and level != 'manage'):
            raise NotPermitted('manage access to the job is required' if minimum == 'manage' else 'edit access to the job is required')
        return row

    def _require_job(self, user_id: int, job_id: str, minimum: str) -> dict:
        from ..bi.access import BIPermissionDenied
        try:
            self.access.require(user_id, job_id, minimum, 'manage embeds of')
        except BIPermissionDenied as exc:
            raise NotPermitted(str(exc)) from None
        except BIError:
            raise JobNotFound('job not found', path=str(job_id)) from None
        return self.jobs.get(user_id, job_id)

    def _scope(self, embed_id: str, kid: str) -> dict:
        return {'schema': KEY_SCHEMA, 'embed_id': embed_id, 'kid': kid}

    def _keys(self, embed_id: str) -> list:
        return self.s.query(self.m.key).filter_by(embed_id=embed_id).all()

    def _install_key(self, row) -> dict:
        """A fresh signing secret becomes ``current``; the old current becomes ``previous`` (and the old previous is dropped).  The text is returned once."""
        if self.key_ring is None or not self.key_ring.available:
            raise BIJobError('the worker key authority is not configured', path='embed')
        secret, kid = secrets.token_urlsafe(32), 'k' + secrets.token_hex(4)
        for key in self._keys(row.id):
            if key.slot == 'previous':
                self.s.delete(key)
            else:
                key.slot = 'previous'
        self.s.flush()
        self.s.add(self.m.key(id=str(uuid.uuid4()), embed_id=row.id, kid=kid, slot='current', key_id=self.key_ring.active_key_id,
                              encrypted_value=self.key_ring.encrypt(secret.encode('utf-8'), self._scope(row.id, kid)), created_at=self._now()))
        self.s.commit()
        return {'kid': kid, 'secret': secret, 'algorithm': tokens.ALGORITHM}

    def _secrets(self, row) -> dict[str, str]:
        found = {}
        if self.key_ring is None or not self.key_ring.available:
            return found
        for key in self._keys(row.id):
            try:
                found[key.kid] = self.key_ring.decrypt(key.encrypted_value, self._scope(row.id, key.kid)).decode('utf-8')
            except Exception:
                continue                                              # fail closed: a key that does not decrypt verifies nothing
        return found

    def _state(self, embed_id: str, **values) -> None:
        self.s.query(self.m.embed).filter_by(id=embed_id).update(values, synchronize_session=False)
        self.s.commit()
        self.s.expire_all()

    def _name_free(self, job_id: str, name: str, own_id: str | None) -> None:
        for other in self.s.query(self.m.embed).filter_by(job_id=job_id).all():
            if other.id != own_id and other.name.casefold() == name.casefold():
                raise JobConflict('an embed with this name already exists on the job', path='embed.name')

    def _present(self, row, *, secret: dict | None = None) -> dict:
        definition = json.loads(row.definition)
        keys = {k.slot: {'kid': k.kid, 'created_at': _iso(k.created_at)} for k in self._keys(row.id)}
        out = {'id': row.id, 'job_id': row.job_id, 'name': row.name, 'target': definition['target'], 'status': row.status, 'disabled_reason': row.disabled_reason,
               'switch': {'by': row.switched_by, 'at': _iso(row.switched_at)}, 'expires_at': _iso(row.expires_at), 'revision': row.revision, 'owner_id': row.user_id,
               'keys': keys, 'definition': definition, 'frame_ancestors': frame_ancestors(definition), 'available': self.available,
               'created_at': _iso(row.created_at), 'updated_at': _iso(row.updated_at)}
        if secret:
            out['new_key'] = secret                                   # the secret is shown once, here, and never again
        return out

    # -- definitions -------------------------------------------------------------------------------------------------------------------
    def catalog(self) -> dict:
        return {'available': self.available, 'modes': list(MODES), 'themes': ['light', 'dark', 'auto'], 'max_token_lifetime': self.caps['max_token_lifetime'],
                'downloads': bool(self.config['allow_downloads']), 'reason': None if self.available else
                'Embeds are switched off on this server. Ask your administrator to turn them on.',
                'admin_setting': None if self.available else 'CDEADMIN_BI_EMBED_ENABLED and the worker key ring'}

    def create(self, user_id: int, job_id: str, raw: Any) -> dict:
        job = self._require_job(user_id, job_id, 'edit')
        if not self.available:
            raise BIJobError('embeds are not available on this server', path='embed')
        definition = normalize_embed(raw, job, self.caps)
        if definition['display']['download'] and not self.config['allow_downloads']:
            raise BIJobError('downloads are switched off on this server (CDEADMIN_BI_EMBED_ALLOW_DOWNLOADS)', path='embed.display.download')
        self._name_free(job_id, definition['name'], None)
        if self.s.query(self.m.embed).filter_by(user_id=user_id).count() >= int(self.config['max_embeds_per_user']):
            raise BIJobError(f'at most {self.config["max_embeds_per_user"]} embeds per user', path='embed')
        now = self._now()
        expires = definition.get('expires_at')
        row = self.m.embed(id=str(uuid.uuid4()), job_id=job_id, user_id=user_id, name=definition['name'], target_kind=definition['target']['kind'],
                           target_name=definition['target']['name'], status='disabled', disabled_reason='new', expires_at=_parse(expires), revision=1,
                           definition=json.dumps(definition, sort_keys=True), created_at=now, updated_at=now)
        self.s.add(row)
        self.s.commit()
        secret = self._install_key(row)
        return self._present(row, secret=secret)

    def update(self, user_id: int, embed_id: str, expected_revision: int, raw: Any) -> dict:
        row = self._visible(user_id, embed_id)
        if row.status == 'revoked':
            raise BIJobError('a revoked embed cannot be changed', path=embed_id)
        if row.revision != expected_revision:
            raise JobConflict('the embed changed since it was read', path=embed_id)
        job = self._require_job(user_id, row.job_id, 'edit')
        old = json.loads(row.definition)
        definition = normalize_embed(raw, job, self.caps)
        if definition['display']['download'] and not self.config['allow_downloads']:
            raise BIJobError('downloads are switched off on this server (CDEADMIN_BI_EMBED_ALLOW_DOWNLOADS)', path='embed.display.download')
        self._name_free(row.job_id, definition['name'], row.id)
        values: dict[str, Any] = dict(name=definition['name'], target_kind=definition['target']['kind'], target_name=definition['target']['name'],
                                      expires_at=_parse(definition.get('expires_at')), definition=json.dumps(definition, sort_keys=True), revision=row.revision + 1,
                                      updated_at=self._now())
        if row.status == 'enabled' and any(old.get(k) != definition.get(k) for k in REVIEWED):
            values.update(status='disabled', disabled_reason='changed', switched_by=None, switched_at=None)      # what is exposed changed: review it again
        self._state(row.id, **values)
        return self._present(self._row(embed_id))

    def get(self, user_id: int, embed_id: str) -> dict:
        return self._present(self._visible(user_id, embed_id))

    def list(self, user_id: int, job_id: str) -> list[dict]:
        level = self.access.level(user_id, job_id)
        if level is None:
            raise JobNotFound('job not found', path=job_id)
        rows = self.s.query(self.m.embed).filter_by(job_id=job_id).order_by(self.m.embed.name).all()
        if level == 'view':
            return []
        return [{k: v for k, v in self._present(r).items() if k not in ('definition', 'keys')} for r in rows]

    def delete(self, user_id: int, embed_id: str) -> dict:
        row = self._visible(user_id, embed_id)
        self.s.delete(row)
        self.s.commit()
        return {'deleted': embed_id}

    # -- the reviewed outward-effect switch --------------------------------------------------------------------------------------------
    def enable(self, user_id: int, embed_id: str, *, actor_kind: str = 'human') -> dict:
        """Turn the embed on.  A person with manage access only; it needs the server switch, a signing key and at least one allowed origin."""
        if actor_kind != 'human':
            raise NotPermitted('an agent cannot switch on an outward effect: a person reviews and approves it')
        row = self._visible(user_id, embed_id, 'manage')
        if not self.available:
            raise BIJobError('embeds are not available on this server', path=embed_id)
        if row.status == 'revoked':
            raise BIJobError('a revoked embed has no keys: make a new one', path=embed_id)
        definition = json.loads(row.definition)
        if not definition['origins']:
            raise BIJobError('add at least one allowed origin: an embed with none cannot be shown anywhere', path='embed.origins')
        if not any(k.slot == 'current' for k in self._keys(row.id)):
            raise BIJobError('the embed has no signing key: rotate to make one', path=embed_id)
        self._state(row.id, status='enabled', disabled_reason=None, switched_by=user_id, switched_at=self._now())
        return self._present(self._row(embed_id))

    def disable(self, user_id: int, embed_id: str) -> dict:
        row = self._visible(user_id, embed_id, 'manage')
        self._state(row.id, status='disabled' if row.status == 'enabled' else row.status, disabled_reason='user', switched_by=user_id, switched_at=self._now())
        return self._present(self._row(embed_id))

    def revoke(self, user_id: int, embed_id: str) -> dict:
        """Destroy the keys for good: every token already issued stops working at once."""
        row = self._visible(user_id, embed_id, 'manage')
        for key in self._keys(row.id):
            self.s.delete(key)
        self.s.commit()
        self._state(row.id, status='revoked', disabled_reason='revoked', switched_by=user_id, switched_at=self._now())
        return self._present(self._row(embed_id))

    def rotate(self, user_id: int, embed_id: str) -> dict:
        row = self._visible(user_id, embed_id, 'edit')
        if row.status == 'revoked':
            raise BIJobError('a revoked embed has no keys', path=embed_id)
        return self._present(self._row(embed_id), secret=self._install_key(row))

    def retire_previous_key(self, user_id: int, embed_id: str) -> dict:
        row = self._visible(user_id, embed_id, 'edit')
        for key in self._keys(row.id):
            if key.slot == 'previous':
                self.s.delete(key)
        self.s.commit()
        return self._present(self._row(embed_id))

    # -- tokens ------------------------------------------------------------------------------------------------------------------------
    def _max_lifetime(self, definition: Mapping) -> int:
        return min(definition['max_token_lifetime_seconds'], self.caps['max_token_lifetime'])

    def _mint(self, row, params: Mapping, claims: Mapping, ttl: int, *, preview: bool) -> tuple[str, int]:
        definition = json.loads(row.definition)
        now = self._epoch()
        payload: dict[str, Any] = {'aud': row.id, 'iat': now, 'nbf': now, 'exp': now + ttl}
        if params:
            payload['params'] = dict(params)
        if claims:
            payload['claims'] = dict(claims)
        if definition['require_jti'] or preview:
            payload['jti'] = secrets.token_urlsafe(16)
        if preview:
            payload['prv'] = True
        try:                                                              # the helper never produces a token the runtime would refuse
            checked = tokens.check_claims(payload, embed_id=row.id, now=now, max_lifetime=self._max_lifetime(definition), leeway=int(self.config['clock_skew']))
            tokens.apply_policy(checked, parameters=parameter_modes(definition), claims=claim_requirements(definition))
        except EmbedTokenError as exc:
            raise BIJobError(f'the token would be refused ({exc.code})', path='embed') from None
        current = next((k for k in self._keys(row.id) if k.slot == 'current'), None)
        secret = self._secrets(row).get(current.kid) if current else None
        if secret is None:
            raise BIJobError('embed has no signing key', path=row.id)
        return tokens.sign(secret, current.kid, payload), now + ttl

    def mint(self, user_id: int, embed_id: str, params: Mapping | None = None, claims: Mapping | None = None, ttl_seconds: int | None = None) -> dict:
        """A token for testing, signed with the current key."""
        if not self.available:
            raise BIJobError('embeds are not available on this server', path=embed_id)
        row = self._visible(user_id, embed_id)
        if row.status == 'revoked':
            raise BIJobError('a revoked embed has no keys', path=embed_id)
        definition = json.loads(row.definition)
        ttl = ttl_seconds if ttl_seconds is not None else min(300, self._max_lifetime(definition))
        if isinstance(ttl, bool) or not isinstance(ttl, int) or not (1 <= ttl <= min(self._max_lifetime(definition), int(self.config['mint_max_seconds']))):
            raise BIJobError('ttl_seconds is outside the embed lifetime cap', path='ttl_seconds')
        token, exp = self._mint(row, params or {}, claims or {}, ttl, preview=False)
        return {'token': token, 'expires_at': _iso(datetime.fromtimestamp(exp, timezone.utc).replace(tzinfo=None)), 'frame_path': f'/cdeadmin/embed/jobs/{row.id}/frame'}

    def preview(self, user_id: int, embed_id: str, params: Mapping | None = None, claims: Mapping | None = None) -> dict:
        """A short-lived, one-time token the application may frame itself, to show what the embed looks like."""
        if not self.available:
            raise BIJobError('embeds are not available on this server', path=embed_id)
        row = self._visible(user_id, embed_id)
        if row.status == 'revoked':
            raise BIJobError('a revoked embed has no keys', path=embed_id)
        ttl = min(int(self.config['preview_seconds']), self._max_lifetime(json.loads(row.definition)))
        token, exp = self._mint(row, params or {}, claims or {}, ttl, preview=True)
        return {'token': token, 'expires_at': _iso(datetime.fromtimestamp(exp, timezone.utc).replace(tzinfo=None)), 'frame_path': f'/cdeadmin/embed/jobs/{row.id}/frame'}

    # -- the public side ---------------------------------------------------------------------------------------------------------------
    def admit_ip(self, address: str) -> None:
        allowed, wait = self._ip.take(address or 'unknown')
        if not allowed:
            raise EmbedRateLimited(wait)

    def authenticate(self, token: str, embed_id: str, *, use: str = 'continue', diagnose: bool = False) -> _Session:
        """The verified session, or :class:`EmbedDenied`.

        Order: syntax, embed lookup, signature (always one constant-time comparison), status, claims and lifetime, declared parameters and claims, per-embed
        budget, one-time id, then the owner's live rights.  Nothing about the embed is revealed before the signature verifies.
        """
        if not self.available and not diagnose:
            raise EmbedDenied('unavailable')
        try:
            parsed = tokens.parse(token)
        except EmbedTokenError as exc:
            tokens.verify_signature(_PLACEHOLDER, {})
            raise EmbedDenied(exc.code) from None
        row = self.s.get(self.m.embed, embed_id) if isinstance(embed_id, str) else None
        keys = self._secrets(row) if row is not None else {}
        verified = tokens.verify_signature(parsed, keys)
        if row is None:
            raise EmbedDenied('unknown_embed')
        if not verified:
            raise EmbedDenied('signature')
        if row.status != 'enabled':
            raise EmbedDenied('disabled')
        now = self._epoch()
        if row.expires_at is not None and row.expires_at <= self._now():
            raise EmbedDenied('embed_expired')
        definition = json.loads(row.definition)
        try:
            checked = tokens.check_claims(parsed.payload, embed_id=row.id, now=now, max_lifetime=self._max_lifetime(definition), leeway=int(self.config['clock_skew']))
            tokens.apply_policy(checked, parameters=parameter_modes(definition), claims=claim_requirements(definition))
        except EmbedTokenError as exc:
            raise EmbedDenied(exc.code) from None
        if definition['require_jti'] and checked['jti'] is None:
            raise EmbedDenied('jti_required')
        if not diagnose:
            allowed, wait = self._embed.take(row.id)
            if not allowed:
                raise EmbedRateLimited(wait)
        if checked['jti'] is not None:
            when = datetime.fromtimestamp(checked['exp'], timezone.utc).replace(tzinfo=None)
            if diagnose:
                use = 'open'
            if use == 'consume':
                if not self._consume(row.id, checked['jti'], when):
                    raise EmbedDenied('replay')
            else:
                used = self._consumed(row.id, checked['jti'])
                if use == 'open' and used:
                    raise EmbedDenied('replay')
                if use == 'continue' and not used:
                    raise EmbedDenied('not_opened')
        session = _Session(row=row, definition=definition, checked=checked, kid=parsed.kid, embed_id=row.id, owner_id=row.user_id, params=checked['params'],
                           claims=checked['claims'], preview=checked['prv'], exp=checked['exp'])
        self._live_checks(session, diagnose)
        return session

    def _consume(self, embed_id: str, jti: str, expires: datetime) -> bool:
        """Mark a one-time id used.  False if it already was (a replay)."""
        self.s.query(self.m.jti).filter(self.m.jti.embed_id == embed_id, self.m.jti.expires_at < self._now()).delete(synchronize_session=False)
        if self.s.get(self.m.jti, (embed_id, jti)) is not None:
            self.s.commit()
            return False
        self.s.add(self.m.jti(embed_id=embed_id, jti=jti, expires_at=expires))
        try:
            self.s.commit()
        except Exception:
            self.s.rollback()
            return False
        return True

    def _consumed(self, embed_id: str, jti: str) -> bool:
        found = self.s.get(self.m.jti, (embed_id, jti))
        return found is not None and found.expires_at >= self._now()

    def _live_checks(self, session: _Session, diagnose: bool) -> None:
        """The owner must still manage the job and the target must exist; if not, the embed turns itself off."""
        row = session.row
        reason = None
        if self.access.level(session.owner_id, row.job_id) != 'manage':
            reason = 'owner_lost_access'
        else:
            try:
                job = self.jobs.get(session.owner_id, row.job_id)
                find(job['displays'] if row.target_kind == 'display' else job.get('dashboards') or [], row.target_name, 'target')
            except (JobNotFound, NotPermitted):
                reason = 'target_missing'
        if reason:
            if not diagnose:
                self._state(row.id, status='disabled', disabled_reason=reason)
            raise EmbedDenied(reason)

    def _count(self, embed_id: str, **counts: int) -> None:
        day = self._now().strftime('%Y-%m-%d')
        entry = self.s.get(self.m.day, (embed_id, day))
        if entry is None:
            entry = self.m.day(embed_id=embed_id, day=day, views=0, runs=0, errors=0)
            self.s.add(entry)
        for key, value in counts.items():
            setattr(entry, key, (getattr(entry, key) or 0) + value)
        self.s.commit()

    def stats(self, user_id: int, embed_id: str, days: int = 7) -> list[dict]:
        row = self._visible(user_id, embed_id)
        since = (self._now() - timedelta(days=max(1, min(int(days), STATS_DAYS)))).strftime('%Y-%m-%d')
        d = self.m.day
        return [{'day': e.day, 'views': e.views, 'runs': e.runs, 'errors': e.errors}
                for e in self.s.query(d).filter(d.embed_id == row.id, d.day >= since).order_by(d.day.desc()).all()]

    # -- what a verified session may see -----------------------------------------------------------------------------------------------
    def _effective(self, session: _Session, viewer: Mapping | None) -> dict:
        """The filter values of a request: the token's declared parameters, and the viewer's own only for parameters declared editable."""
        modes = parameter_modes(session.definition)
        values = {k: v for k, v in (session.params or {}).items() if k in modes}
        for key, value in (viewer or {}).items():
            if modes.get(key) == 'editable':
                values[key] = value
        return values

    def _job(self, session: _Session) -> dict:
        return scoped_job(self.jobs.get(session.owner_id, session.row.job_id), session.owner_id)

    def view(self, session: _Session, viewer_filters: Mapping | None = None, *, width: float | None = None, height: float | None = None) -> dict:
        """The picture of the embed: ``{svg, title, rows, stale}``.  Runs as the owner, under the result policy; the picture carries no row that the display hides."""
        definition, row = session.definition, session.row
        shown = definition['display']
        try:
            out = render_target(self._job(session), row.target_kind, row.target_name, self._effective(session, viewer_filters), self.read_rows_for(session.owner_id),
                                show_title=shown['title'], border=shown['border'], theme=shown['theme'], max_rows=int(definition['max_rows']), width=width, height=height)
        except Exception as exc:                                    # whatever went wrong, the caller learns nothing: it is counted and logged by the caller
            self._count(row.id, errors=1)
            raise EmbedDenied('run_failed') from exc
        self._count(row.id, views=1, runs=1)
        return out

    def export(self, session: _Session, fmt: str, viewer_filters: Mapping | None = None) -> dict:
        """The rows as a file.  Needs the server setting, the embed's download switch and the display's result policy; hidden columns are never in it."""
        definition, row = session.definition, session.row
        if not (self.config['allow_downloads'] and definition['display']['download']):
            raise EmbedDenied('download_off')
        if row.target_kind != 'display':
            raise EmbedDenied('download_off')
        job, reader = self._job(session), self.read_rows_for(session.owner_id)
        display = find(job['displays'], row.target_name, 'display')
        allowed = (display.get('result_policy') or {}).get('export') or {}
        if not allowed.get('allowed') or fmt not in allowed.get('formats', []) or fmt not in RESULT_FORMATS:
            raise EmbedDenied('download_off')
        table = display_table(reader, job, dict(display, row_limit=min(display.get('row_limit', 2000), int(definition['max_rows']))), self._effective(session, viewer_filters))
        self._count(row.id, runs=1)
        return export_result(table['columns'], table['rows'], fmt, display['name'])


def _parse(value: Any) -> datetime | None:
    if not value:
        return None
    return _naive(datetime.fromisoformat(str(value).replace('Z', '+00:00')))


__all__ = ['JobEmbedService', 'normalize_embed', 'DEFAULTS', 'render_target', 'display_widget']
