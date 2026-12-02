##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2026, The ScratchBird Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Alerts and subscriptions on the displays and dashboards of a job (docs/ANALYTICS_MODULE.md AN-DLV-01 to AN-DLV-07, AN-DLV-13).

The condition, schedule, channel and webhook code is the one the earlier BI module proved (``bi.alert_models``, ``bi.alert_delivery``,
``bi.webhook``); this module only re-keys it to jobs.  What is new here:

* **The outward-effect switch.**  A delivery is created ``off``.  Only a human with *manage* on the job turns it on, an agent never can, and
  approving a job never does.  Changing what leaves (recipients, channels, target, filters, format, profile endpoint) switches it off again.
* **One result pipeline.**  Data comes from ``runner.display_table``: the same result policy, filters and aggregation the viewer uses, so a recipient
  never gets a column the viewer would not see, and a subscription export must be one the display's policy allows.
* **Runs as the owner, while the application is open**, through the owner's open connections (like the cache refresh).  A closed connection is
  recorded and retried at the next due time; it does not count towards the automatic pause.
* **At most once.**  A due run is claimed (its next time is written first); a run missed by more than an hour is recorded as a misfire, not
  run late; a send whose outcome is not known is recorded as such and never repeated.
"""

from __future__ import annotations

import json
import uuid
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from typing import Any, Callable, Mapping

from ..bi.alert_delivery import AlertDelivery, Attachment, Dispatch, DELIVERED, FAILED, SKIPPED, UNKNOWN
from ..bi.alert_models import (
    AlertError, AlertEvaluationError, FIRE_ON, schedule_interval_seconds, KINDS, MAX_CHANNELS, MAX_FAILURES, MAX_PARAMETERS, MIN_MUTE, MAX_MUTE, advance, build_preview, describe_condition,
    evaluate_condition, number_text, validate_channel, validate_condition, validate_schedule,
)
from .display import RESULT_FORMATS, export_result
from .errors import BIJobError, NotPermitted
from .service import JobConflict, JobNotFound
from .runner import display_table, find, scoped_job

TARGETS = ('display', 'dashboard')
MAX_NAME = 256
MIN_INTERVAL_SECONDS = 300          # no schedule runs more often than every five minutes (AN-DLV-05)
MAX_PER_USER = 50
MISFIRE_SECONDS = 3600
RUN_NOW_SECONDS = 15
KEEP_EVENTS = 200
KEEP_NOTIFICATIONS = 200
MAX_DASHBOARD_CARDS = 12
MESSAGE_ROWS = 5
SUBSCRIPTION_FORMATS = ('csv', 'xlsx', 'pdf', 'svg', 'json', 'jsonl')

# What a change of these fields does: the delivery goes back to ``off`` until a manager reviews it again.
REVIEWED_FIELDS = ('target', 'filters', 'channels', 'format', 'endpoint_id')


def _naive(moment: datetime) -> datetime:
    return moment.astimezone(timezone.utc).replace(tzinfo=None) if moment.tzinfo else moment


def _iso(moment: datetime | None) -> str | None:
    return moment.replace(microsecond=0).isoformat() + 'Z' if moment else None


def next_run(schedule: Mapping, after: datetime) -> datetime:
    """The first scheduled instant after ``after`` (naive UTC), in the schedule's time zone."""
    from zoneinfo import ZoneInfo
    from croniter import croniter
    zone = ZoneInfo(schedule['timezone'])
    local = after.replace(tzinfo=timezone.utc).astimezone(zone)
    return _naive(croniter(schedule['expression'], local).get_next(datetime))


def _wrap(fn, *args, **kwargs):
    """The earlier module's validation errors, as the job module's."""
    try:
        return fn(*args, **kwargs)
    except AlertError as exc:
        raise BIJobError(str(exc), path='delivery') from None


def normalize_delivery(raw: Any, owner_id: int, job: Mapping) -> dict:
    """Validate a delivery definition against the job it belongs to and return its normalised form.

    ``{kind, name, target: {kind, name}, endpoint_id, schedule, filters, channels, condition, fire_on, format}``
    """
    if not isinstance(raw, Mapping):
        raise BIJobError('a delivery must be an object', path='delivery')
    kind = raw.get('kind', 'alert')
    if kind not in KINDS:
        raise BIJobError('kind must be alert or subscription', path='delivery.kind')
    name = str(raw.get('name') or '').strip()
    if not name or len(name) > MAX_NAME:
        raise BIJobError('a delivery needs a name of at most 256 characters', path='delivery.name')
    target = raw.get('target')
    if not isinstance(target, Mapping) or target.get('kind') not in TARGETS or not str(target.get('name') or ''):
        raise BIJobError('target must name a display or a dashboard of the job', path='delivery.target')
    target = {'kind': target['kind'], 'name': str(target['name'])}
    if kind == 'alert' and target['kind'] != 'display':
        raise BIJobError('an alert watches one display', path='delivery.target')
    if target['kind'] == 'display':
        display = find(job['displays'], target['name'], 'display')
    else:
        display = None
        find(job.get('dashboards') or [], target['name'], 'dashboard')
    filters = raw.get('filters') or {}
    if not isinstance(filters, Mapping) or len(filters) > MAX_PARAMETERS or any(not isinstance(k, str) or not k or len(k) > 128 for k in filters):
        raise BIJobError('filters must be an object of column and value, at most 64', path='delivery.filters')
    channels_raw = raw.get('channels') or []
    if not isinstance(channels_raw, list) or not channels_raw or len(channels_raw) > MAX_CHANNELS:
        raise BIJobError(f'channels must be 1 to {MAX_CHANNELS} entries', path='delivery.channels')
    channels = [_wrap(validate_channel, c, owner_id, kind) for c in channels_raw]
    endpoint_id = raw.get('endpoint_id')
    if endpoint_id is not None and (not isinstance(endpoint_id, str) or not endpoint_id or len(endpoint_id) > 36):
        raise BIJobError('endpoint_id must name the endpoint whose delivery profiles are used', path='delivery.endpoint_id')
    if any(c['type'] in ('email', 's3') for c in channels) and not endpoint_id:
        raise BIJobError('email and object storage use the delivery profiles of an endpoint: choose one', path='delivery.endpoint_id')
    schedule = _wrap(validate_schedule, raw.get('schedule'))
    if schedule_interval_seconds(schedule) < MIN_INTERVAL_SECONDS:
        raise BIJobError('a schedule runs at most every 5 minutes', path='delivery.schedule')
    out: dict[str, Any] = {'kind': kind, 'name': name, 'target': target, 'endpoint_id': endpoint_id,
                           'schedule': schedule, 'filters': dict(filters), 'channels': channels,
                           'condition': None, 'fire_on': None, 'format': None}
    if kind == 'alert':
        out['condition'] = _wrap(validate_condition, raw.get('condition'))
        fire_on = raw.get('fire_on', 'transition')
        if fire_on not in FIRE_ON:
            raise BIJobError('fire_on must be transition or every_evaluation', path='delivery.fire_on')
        out['fire_on'] = fire_on
        return out
    fmt = raw.get('format')
    if fmt is None and any(c['type'] != 'in_app' for c in channels):
        raise BIJobError('a subscription needs an export format', path='delivery.format')
    if fmt is not None:
        if fmt not in SUBSCRIPTION_FORMATS or fmt not in RESULT_FORMATS:
            raise BIJobError(f'format must be one of {", ".join(SUBSCRIPTION_FORMATS)}', path='delivery.format')
        shown = [display] if display else [d for d in job['displays'] if d['name'] in _dashboard_displays(job, target['name'])]
        for d in shown:
            allowed = (d.get('result_policy') or {}).get('export') or {}
            if not allowed.get('allowed') or fmt not in allowed.get('formats', []):
                raise BIJobError(f'the display {d["name"]} does not allow exporting as {fmt}: change its result policy first', path='delivery.format')
    out['format'] = fmt
    return out


def _dashboard_displays(job: Mapping, name: str) -> list[str]:
    board = find(job.get('dashboards') or [], name, 'dashboard')
    names = [c['display'] for c in board.get('cards') or [] if c.get('kind') == 'display' and c.get('display')]
    return list(dict.fromkeys(names))[:MAX_DASHBOARD_CARDS]


def _present(row, *, detail: bool, viewer_id: int) -> dict:
    definition = json.loads(row.definition)
    out = {'id': row.id, 'job_id': row.job_id, 'kind': row.kind, 'name': row.name, 'target': definition['target'],
           'status': row.status, 'pause_reason': row.pause_reason, 'muted_until': _iso(row.muted_until), 'breach_state': row.breach_state,
           'switch': {'state': row.switch_state, 'by': row.switched_by, 'at': _iso(row.switched_at)},
           'schedule': definition['schedule'], 'next_run_at': _iso(row.next_run_at), 'last_evaluated_at': _iso(row.last_evaluated_at),
           'last_fired_at': _iso(row.last_fired_at), 'consecutive_failures': row.consecutive_failures, 'revision': row.revision,
           'owner_id': row.user_id, 'mine': row.user_id == viewer_id, 'condition_text': describe_condition(definition['condition'])
           if definition.get('condition') else None, 'created_at': _iso(row.created_at), 'updated_at': _iso(row.updated_at)}
    if row.last_value:
        out['last_value'] = json.loads(row.last_value)
    if detail:
        out['definition'] = definition
    return out


class _Notifications:
    """The in-app notification store the channel code writes to (it expects the earlier module's repository shape)."""

    def __init__(self, session, models):
        self.s, self.models = session, models

    def add_notification(self, *, user_id, endpoint_id, alert_id, kind, resource_type, resource_id, title, body, data, created_at, read_at):
        row = self.models['notification'](id=str(uuid.uuid4()), user_id=user_id, job_id=resource_id, delivery_id=alert_id, kind=kind,
                                          title=title[:256], body=body, data=data, created_at=created_at, read_at=read_at)
        self.s.add(row)
        self.s.commit()
        return row

    def prune_notifications(self, user_id, endpoint_id, keep):
        n = self.models['notification']
        stale = self.s.query(n).filter_by(user_id=user_id).order_by(n.created_at.desc(), n.id.desc()).offset(keep).all()
        for row in stale:
            self.s.delete(row)
        if stale:
            self.s.commit()


class _AccessShim:
    """What the channel code asks of access: the user directory, and a user's level on the resource (the job)."""

    def __init__(self, access, directory):
        self.directory = directory
        self._access = access

    def level(self, user_id, resource_type, endpoint_id, resource_id):
        return self._access.level(user_id, resource_id)


class JobDeliveryService:
    """Create, review, run and report the alerts and subscriptions of jobs.

    ``jobs`` is a ``BIJobService`` (every read goes through its access checks), ``access`` a ``JobAccess``, ``read_rows_for(user_id)`` gives the
    rows reader of a run as that user, and ``delivery`` / ``webhook`` are the report delivery service (profiles and sending) and the webhook channel;
    both may be ``None``, and a channel that needs a missing one is skipped with a code, never silently dropped.
    """

    def __init__(self, session, jobs, access, directory, read_rows_for: Callable[[int], Callable], *, delivery=None, webhook=None,
                 external: Mapping | None = None, clock: Callable[[], datetime] | None = None):
        from pgadmin.model import BIJobDelivery, BIJobDeliveryEvent, BIJobNotification
        self.s, self.jobs, self.access, self.directory = session, jobs, access, directory
        self.read_rows_for = read_rows_for
        self.clock = clock or (lambda: datetime.now(timezone.utc))
        self.models = {'delivery': BIJobDelivery, 'event': BIJobDeliveryEvent, 'notification': BIJobNotification}
        self.channels = AlertDelivery(SimpleNamespace(access=_AccessShim(access, directory)), _Notifications(session, self.models), delivery=delivery,
                                      webhook=webhook, external=external or {}, policy_bound=lambda _subject: False, clock=self.clock,
                                      notify_keep=KEEP_NOTIFICATIONS)

    # -- small helpers ---------------------------------------------------------------------------------------------------------
    def _now(self) -> datetime:
        return _naive(self.clock())

    def _row(self, delivery_id: str):
        row = self.s.get(self.models['delivery'], delivery_id) if isinstance(delivery_id, str) else None
        if row is None:
            raise JobNotFound('delivery not found', path=str(delivery_id))
        return row

    def _visible(self, user_id: int, delivery_id: str, minimum: str = 'view'):
        """The row if the caller may see it: no view access to the job looks like a missing delivery; others' deliveries need edit."""
        row = self._row(delivery_id)
        level = self.access.level(user_id, row.job_id)
        if level is None:
            raise JobNotFound('delivery not found', path=delivery_id)
        if row.user_id != user_id and level == 'view':
            raise JobNotFound('delivery not found', path=delivery_id)
        if minimum == 'manage' and level != 'manage':
            raise NotPermitted('manage access to the job is required')
        if minimum == 'edit' and row.user_id != user_id and level not in ('edit', 'manage'):
            raise NotPermitted('edit access to the job is required')
        return row, level

    def _state(self, delivery_id: str, **values) -> None:
        """Update state columns in place, so an evaluation never overwrites a definition edit or a mute made while it ran."""
        n = self.models['delivery']
        self.s.query(n).filter_by(id=delivery_id).update(values, synchronize_session=False)
        self.s.commit()

    def _event(self, row, trigger: str, outcome: str, *, fired=False, suppressed=None, value=None, deliveries=(), error_class=None,
               error_message=None, job_version=None) -> None:
        e = self.models['event']
        self.s.add(e(id=str(uuid.uuid4()), delivery_id=row.id, trigger=trigger, outcome=outcome, fired=fired, suppressed=suppressed,
                     job_version=job_version, value=json.dumps(value) if value is not None else None, deliveries=json.dumps(list(deliveries)),
                     error_class=error_class, error_message=error_message, created_at=self._now()))
        self.s.commit()
        stale = self.s.query(e).filter_by(delivery_id=row.id).order_by(e.created_at.desc(), e.id.desc()).offset(KEEP_EVENTS).all()
        for old in stale:
            self.s.delete(old)
        if stale:
            self.s.commit()

    # -- definitions -------------------------------------------------------------------------------------------------------------
    def catalog(self, user_id: int) -> dict:
        """What a delivery form offers: the channel types, operators, formats and the schedule presets."""
        from ..bi.alert_models import AGAINST, AGGREGATES, CHANNEL_TYPES, OPERATORS
        profiles = []
        sender = self.channels.delivery
        if sender is not None:
            try:
                profiles = sender.catalog().get('profiles', [])                      # secret-free: id, label, kind, formats
            except Exception:
                profiles = []
        hooks = []
        if self.channels.webhook is not None:
            try:
                hooks = self.channels.webhook.catalog()
            except Exception:
                hooks = []
        return {'endpoints': self._endpoints(user_id), 'profiles': profiles, 'webhook_hosts': hooks,
                'kinds': list(KINDS), 'targets': list(TARGETS), 'channels': list(CHANNEL_TYPES), 'operators': list(OPERATORS),
                'aggregates': list(AGGREGATES), 'against': list(AGAINST), 'fire_on': list(FIRE_ON), 'formats': list(SUBSCRIPTION_FORMATS),
                'max_channels': MAX_CHANNELS, 'mute_minutes': [int(MIN_MUTE.total_seconds() // 60), int(MAX_MUTE.total_seconds() // 60)],
                'presets': [{'id': 'hourly', 'expression': '0 * * * *'}, {'id': 'daily', 'expression': '0 8 * * *'},
                            {'id': 'weekdays', 'expression': '0 8 * * 1-5'}, {'id': 'weekly', 'expression': '0 8 * * 1'}]}

    def _endpoints(self, user_id: int) -> list[dict]:
        """The caller's own endpoints, which hold the delivery profiles a delivery may name: ``[{id, label}]``."""
        from pgadmin.model import EndpointProfile, Server
        out = []
        for row in self.s.query(EndpointProfile).filter(EndpointProfile.user_id == user_id).all():
            server = self.s.get(Server, row.legacy_server_id) if row.legacy_server_id else None
            out.append({'id': row.id, 'label': server.name if server is not None else row.id[:8]})
        return sorted(out, key=lambda e: e['label'].casefold())

    def preview_schedule(self, value: Any, count: int = 5) -> list[str]:
        schedule = _wrap(validate_schedule, value)
        moment, out = self._now(), []
        for _ in range(max(1, min(count, 10))):
            moment = next_run(schedule, moment)
            out.append(_iso(moment))
        return out

    def create(self, user_id: int, job_id: str, raw: Any) -> dict:
        job = self._require(user_id, job_id, 'edit')
        definition = normalize_delivery(raw, user_id, job)
        now = self._now()
        n = self.models['delivery']
        row = n(id=str(uuid.uuid4()), job_id=job_id, user_id=user_id, endpoint_id=definition['endpoint_id'], kind=definition['kind'],
                name=definition['name'], target_kind=definition['target']['kind'], target_name=definition['target']['name'], status='active',
                breach_state='unknown', pending_notify=False, consecutive_failures=0, schedule_anchor=now, next_run_at=None,
                switch_state='off', revision=1, definition=json.dumps(definition, sort_keys=True), created_at=now, updated_at=now)
        self._name_free(job_id, definition['kind'], definition['name'], None)
        if self.s.query(n).filter_by(user_id=user_id).count() >= MAX_PER_USER:
            raise BIJobError(f'at most {MAX_PER_USER} alerts and subscriptions per user', path='delivery')
        self.s.add(row)
        self.s.commit()
        return _present(row, detail=True, viewer_id=user_id)

    def _name_free(self, job_id: str, kind: str, name: str, own_id: str | None) -> None:
        """Names are unique per job and kind, ignoring case.  Checked here because the store reports the clash only as a driver error."""
        n = self.models['delivery']
        for other in self.s.query(n).filter_by(job_id=job_id, kind=kind).all():
            if other.id != own_id and other.name.casefold() == name.casefold():
                raise JobConflict('a delivery of this kind with this name already exists on the job', path='delivery.name')

    def _require(self, user_id: int, job_id: str, minimum: str) -> dict:
        from ..bi.access import BIPermissionDenied
        from ..bi.models import BIError
        try:
            self.access.require(user_id, job_id, minimum, 'manage deliveries of')
        except BIPermissionDenied as exc:
            raise NotPermitted(str(exc)) from None
        except BIError:
            raise JobNotFound('job not found', path=str(job_id)) from None
        return self.jobs.get(user_id, job_id)

    def update(self, user_id: int, delivery_id: str, expected_revision: int, raw: Any) -> dict:
        row, _level = self._visible(user_id, delivery_id, 'edit')
        if row.revision != expected_revision:
            raise JobConflict('the delivery changed since it was read', path=delivery_id)
        job = self._require(user_id, row.job_id, 'edit')
        old = json.loads(row.definition)
        definition = normalize_delivery(dict(raw, kind=row.kind), row.user_id, job)
        changed = [k for k in REVIEWED_FIELDS if old.get(k) != definition.get(k)]
        now = self._now()
        values: dict[str, Any] = dict(name=definition['name'], target_kind=definition['target']['kind'], target_name=definition['target']['name'],
                                      endpoint_id=definition['endpoint_id'], definition=json.dumps(definition, sort_keys=True), revision=row.revision + 1,
                                      updated_at=now)
        if changed and row.switch_state == 'on':
            values.update(switch_state='off', switched_by=None, switched_at=None, next_run_at=None)   # a change of what leaves is reviewed again
        elif old.get('schedule') != definition['schedule'] and row.switch_state == 'on' and row.status == 'active':
            values['next_run_at'] = next_run(definition['schedule'], now)
        if old.get('condition') != definition.get('condition'):
            values.update(breach_state='unknown', pending_notify=False, last_value=None)
        self._name_free(row.job_id, row.kind, definition['name'], row.id)
        self._state(row.id, **values)
        self.s.expire_all()
        return _present(self._row(delivery_id), detail=True, viewer_id=user_id)

    def delete(self, user_id: int, delivery_id: str) -> dict:
        row, _ = self._visible(user_id, delivery_id, 'edit')
        self.s.delete(row)
        self.s.commit()
        return {'deleted': delivery_id}

    def get(self, user_id: int, delivery_id: str) -> dict:
        row, level = self._visible(user_id, delivery_id)
        return _present(row, detail=row.user_id == user_id or level in ('edit', 'manage'), viewer_id=user_id)

    def list(self, user_id: int, job_id: str) -> list[dict]:
        level = self.access.level(user_id, job_id)
        if level is None:
            raise JobNotFound('job not found', path=job_id)
        n = self.models['delivery']
        rows = self.s.query(n).filter_by(job_id=job_id).order_by(n.kind, n.name).all()
        if level == 'view':
            rows = [r for r in rows if r.user_id == user_id]
        return [_present(r, detail=False, viewer_id=user_id) for r in rows]

    # -- the reviewed outward-effect switch (AN-DLV-13) -----------------------------------------------------------------------
    def set_switch(self, user_id: int, delivery_id: str, on: bool, *, actor_kind: str = 'human') -> dict:
        """Turn a delivery's outward effect on or off.  Only a human with manage access to the job; nothing else turns it on."""
        if actor_kind != 'human':
            raise NotPermitted('an agent cannot switch on an outward effect: a person reviews and approves it')
        row, _ = self._visible(user_id, delivery_id, 'manage')
        now = self._now()
        if on:
            definition = json.loads(row.definition)
            if self.access.level(row.user_id, row.job_id) is None:
                raise BIJobError('the owner of the delivery can no longer read the job', path=delivery_id)
            self._state(row.id, switch_state='on', switched_by=user_id, switched_at=now, updated_at=now,
                        next_run_at=next_run(definition['schedule'], now) if row.status == 'active' else None)
        else:
            self._state(row.id, switch_state='off', switched_by=user_id, switched_at=now, updated_at=now, next_run_at=None)
        self.s.expire_all()
        return _present(self._row(delivery_id), detail=False, viewer_id=user_id)

    # -- mute, pause, resume ------------------------------------------------------------------------------------------------------
    def mute(self, user_id: int, delivery_id: str, minutes: int) -> dict:
        row, _ = self._visible(user_id, delivery_id, 'edit')
        span = timedelta(minutes=int(minutes))
        if not (MIN_MUTE <= span <= MAX_MUTE):
            raise BIJobError('a mute lasts 1 minute to 90 days', path='minutes')
        self._state(row.id, muted_until=self._now() + span)
        self.s.expire_all()
        return _present(self._row(delivery_id), detail=False, viewer_id=user_id)

    def unmute(self, user_id: int, delivery_id: str) -> dict:
        row, _ = self._visible(user_id, delivery_id, 'edit')
        self._state(row.id, muted_until=None)
        self.s.expire_all()
        return _present(self._row(delivery_id), detail=False, viewer_id=user_id)

    def rearm(self, user_id: int, delivery_id: str) -> dict:
        """Forget the breach state, so the next breach notifies again."""
        row, _ = self._visible(user_id, delivery_id, 'edit')
        self._state(row.id, breach_state='unknown', pending_notify=False)
        self.s.expire_all()
        return _present(self._row(delivery_id), detail=False, viewer_id=user_id)

    def pause(self, user_id: int, delivery_id: str, reason: str = 'user') -> dict:
        row, _ = self._visible(user_id, delivery_id, 'edit')
        self._state(row.id, status='paused', pause_reason=reason, paused_at=self._now(), next_run_at=None)
        self.s.expire_all()
        return _present(self._row(delivery_id), detail=False, viewer_id=user_id)

    def resume(self, user_id: int, delivery_id: str) -> dict:
        row, _ = self._visible(user_id, delivery_id, 'edit')
        now = self._now()
        definition = json.loads(row.definition)
        self._state(row.id, status='active', pause_reason=None, paused_at=None, consecutive_failures=0,
                    next_run_at=next_run(definition['schedule'], now) if row.switch_state == 'on' else None)
        self.s.expire_all()
        return _present(self._row(delivery_id), detail=False, viewer_id=user_id)

    # -- history and notifications ------------------------------------------------------------------------------------------------
    def history(self, user_id: int, delivery_id: str, limit: int = 50) -> list[dict]:
        row, level = self._visible(user_id, delivery_id)
        e = self.models['event']
        out = []
        for ev in self.s.query(e).filter_by(delivery_id=row.id).order_by(e.created_at.desc(), e.id.desc()).limit(max(1, min(limit, KEEP_EVENTS))):
            deliveries = json.loads(ev.deliveries)
            if row.user_id != user_id and level != 'manage':        # an editor sees outcomes, not where they went
                deliveries = [{'channel': d.get('channel'), 'state': d.get('state'), 'code': d.get('code')} for d in deliveries]
            out.append({'id': ev.id, 'trigger': ev.trigger, 'outcome': ev.outcome, 'fired': ev.fired, 'suppressed': ev.suppressed,
                        'value': json.loads(ev.value) if ev.value else None, 'deliveries': deliveries, 'error_class': ev.error_class,
                        'error_message': ev.error_message, 'at': _iso(ev.created_at)})
        return out

    def notifications(self, user_id: int, *, unread_only: bool = False, limit: int = 50) -> dict:
        n = self.models['notification']
        query = self.s.query(n).filter_by(user_id=user_id)
        unread = query.filter(n.read_at.is_(None)).count()
        if unread_only:
            query = query.filter(n.read_at.is_(None))
        rows = query.order_by(n.created_at.desc(), n.id.desc()).limit(max(1, min(limit, KEEP_NOTIFICATIONS))).all()
        return {'unread': unread, 'items': [{'id': r.id, 'job_id': r.job_id, 'delivery_id': r.delivery_id, 'kind': r.kind, 'title': r.title,
                                             'body': r.body, 'data': json.loads(r.data or '{}'), 'at': _iso(r.created_at), 'read': r.read_at is not None}
                                            for r in rows]}

    def mark_read(self, user_id: int, ids: list[str] | None = None) -> dict:
        n = self.models['notification']
        query = self.s.query(n).filter_by(user_id=user_id).filter(n.read_at.is_(None))
        if ids is not None:
            query = query.filter(n.id.in_(list(ids)))
        count = query.update({'read_at': self._now()}, synchronize_session=False)
        self.s.commit()
        return {'marked': count}

    # -- running -------------------------------------------------------------------------------------------------------------------
    def test(self, user_id: int, delivery_id: str) -> dict:
        """Evaluate now and report what would happen; nothing is sent and no state changes."""
        row, _ = self._visible(user_id, delivery_id, 'edit')
        return self._execute(row, trigger='test', live=False)

    def run_now(self, user_id: int, delivery_id: str) -> dict:
        """Evaluate and, if the delivery is switched on, send now.  At most one run every 15 seconds."""
        row, _ = self._visible(user_id, delivery_id, 'edit')
        if row.switch_state != 'on':
            raise BIJobError('switch the delivery on before it sends anything; use test to see what it would do', path=delivery_id)
        if row.last_evaluated_at and (self._now() - row.last_evaluated_at).total_seconds() < RUN_NOW_SECONDS:
            raise BIJobError('wait a few seconds between runs', path=delivery_id)
        return self._execute(row, trigger='manual', live=True)

    def run_due(self) -> int:
        """Run every switched-on, active delivery that is due.  Returns the number run.  Called by the scheduler tick."""
        now = self._now()
        n = self.models['delivery']
        ran = 0
        for row in self.s.query(n).filter(n.switch_state == 'on', n.status == 'active', n.next_run_at.isnot(None), n.next_run_at <= now).all():
            scheduled = row.next_run_at
            schedule = json.loads(row.definition)['schedule']
            claimed = self.s.query(n).filter_by(id=row.id, next_run_at=scheduled).update(
                {'next_run_at': next_run(schedule, now)}, synchronize_session=False)
            self.s.commit()
            if not claimed:
                continue                                     # another worker took it
            self.s.expire_all()
            row = self._row(row.id)
            if (now - scheduled).total_seconds() > MISFIRE_SECONDS:
                self._event(row, 'schedule', 'misfired', error_class='misfire', error_message='the application was not running at the scheduled time')
                continue
            try:
                self._execute(row, trigger='schedule', live=True)
            except (BIJobError, NotPermitted, JobNotFound):
                pass                                          # already paused or recorded: one delivery never stops the others
            except Exception as exc:
                self.s.rollback()
                self._state(row.id, consecutive_failures=row.consecutive_failures + 1, last_evaluated_at=self._now())
                self._event(row, 'schedule', 'error', error_class=type(exc).__name__, error_message='the run failed unexpectedly')
            ran += 1
        return ran

    def _pause_for(self, row, reason: str, trigger: str) -> None:
        self._state(row.id, status='paused', pause_reason=reason, paused_at=self._now(), next_run_at=None)
        self._event(row, trigger, 'paused', error_class=reason)

    def _execute(self, row, *, trigger: str, live: bool) -> dict:
        definition = json.loads(row.definition)
        owner = row.user_id
        try:
            full = self.jobs.get(owner, row.job_id)
        except (NotPermitted, JobNotFound):
            if live:
                self._pause_for(row, 'access_lost', trigger)
            raise BIJobError('the owner of the delivery can no longer read the job', path=row.id) from None
        job = scoped_job(full, owner)
        try:
            find(job['displays'] if definition['target']['kind'] == 'display' else job.get('dashboards') or [], definition['target']['name'], 'target')
        except JobNotFound:
            if live:
                self._pause_for(row, 'target_missing', trigger)
            raise
        reader = self.read_rows_for(owner)
        subject = SimpleNamespace(id=row.id, user_id=owner, endpoint_id=row.endpoint_id, resource_type='job', resource_id=row.job_id, kind=row.kind, name=row.name)
        try:
            if row.kind == 'alert':
                report = self._alert(row, subject, definition, job, reader, trigger, live)
            else:
                report = self._subscription(row, subject, definition, job, reader, trigger, live)
        except _Unavailable as exc:                         # a connection that is not open, or a reading that failed this time
            if live:
                failures = row.consecutive_failures + (0 if exc.transient else 1)
                self._state(row.id, consecutive_failures=failures, last_evaluated_at=self._now())
                self._event(row, trigger, exc.code, error_class=exc.code, error_message=str(exc)[:300], job_version=full.get('version'))
                if failures >= MAX_FAILURES:
                    self._pause_for(row, 'repeated_failures', trigger)
            return {'outcome': exc.code, 'error': str(exc)[:300]}
        return report

    def _table(self, job, display, reader, filters):
        try:
            return display_table(reader, job, display, filters)
        except (BIJobError, JobNotFound) as exc:
            text = str(exc)
            if 'no open connection' in text:
                raise _Unavailable('connection_not_open', text, transient=True) from None
            raise _Unavailable('read_failed', text) from None
        except Exception as exc:
            if type(exc).__name__ == 'EndpointRegistrationError':
                raise _Unavailable('connection_not_open', 'The connection is not open.', transient=True) from None
            raise _Unavailable('read_failed', type(exc).__name__) from None

    def _alert(self, row, subject, definition, job, reader, trigger, live) -> dict:
        display = find(job['displays'], definition['target']['name'], 'display')
        table = self._table(job, display, reader, definition['filters'])
        condition = definition['condition']
        if condition['type'] == 'metric':
            metric = condition['metric']
            if metric['kind'] == 'row_count':
                if table['truncated']:
                    raise _Unavailable('result_truncated', 'The result is cut at the row limit, so a row count is not reliable.')
            else:
                if metric['column'] in table['redacted']:
                    raise _Unavailable('column_redacted', 'The condition uses a column the display hides.')
                if metric['column'] not in table['columns']:
                    raise _Unavailable('column_missing', 'The condition column is not in the display result.')
                if table['truncated'] and metric['aggregate'] != 'first':
                    raise _Unavailable('result_truncated', 'The result is cut at the row limit.')
        previous = None
        if row.last_value:
            previous = json.loads(row.last_value).get('value')
        records = [dict(zip(table['columns'], r)) for r in table['rows']]      # the condition code reads rows by column name
        try:
            outcome = evaluate_condition(condition, columns=table['columns'], rows=records, row_count=table['row_count'], previous=previous)
        except AlertEvaluationError as exc:
            raise _Unavailable(str(exc), 'The condition column is not numeric.' if 'numeric' in str(exc) else 'The condition could not be evaluated.') from None
        now = self._now()
        muted = bool(row.muted_until and now < row.muted_until)
        adv = advance(breach_state=row.breach_state, pending_notify=bool(row.pending_notify), breached=outcome['breached'],
                      fire_on=definition['fire_on'], muted=muted)
        preview = build_preview(table['columns'], records, MESSAGE_ROWS)
        title = f'Alert "{row.name}" fired'
        lines = [f'{title} on "{definition["target"]["name"]}" in "{job["name"]}".', 'Condition: ' + describe_condition(condition),
                 'Value: ' + number_text(outcome['value'])]
        if outcome['previous'] is not None:
            lines.append('Previous: ' + number_text(outcome['previous']))
        if outcome['change'] is not None:
            lines.append('Change: ' + number_text(outcome['change']))
        if table['stale']:
            lines.append('Note: the data of this display is stale (its cache has not refreshed as scheduled).')
        text = '\n'.join(lines)
        message = {'schema': 'cdeadmin.bi-job-alert.v1', 'event': 'alert.fired', 'alert': {'id': row.id, 'name': row.name},
                   'job': {'id': row.job_id, 'name': job['name'], 'revision': job['revision'], 'status': job['status']},
                   'display': definition['target']['name'], 'evaluated_at': _iso(now), 'condition': describe_condition(condition),
                   'value': outcome['value'], 'previous': outcome['previous'], 'change': outcome['change'], 'reason': adv['reason'],
                   'stale': table['stale'], 'preview': preview}
        dispatch = Dispatch(subject, definition, str(uuid.uuid4()), title, text, message, stamp=now.strftime('%Y%m%dT%H%M%S'))
        label = ('breach' if outcome['breached'] else 'ok') if outcome['breached'] is not None else outcome['detail']
        value = {'value': outcome['value'], 'previous': outcome['previous'], 'change': outcome['change'], 'detail': outcome['detail'],
                 'row_count': table['row_count'], 'at': _iso(now)}
        report = {'outcome': dict(value, breached=outcome['breached'], label=label), 'would_fire': adv['fire'], 'reason': adv['reason'],
                  'suppressed': adv['suppressed'], 'breach_state_after': adv['breach_state'],
                  'message': {'title': title, 'text': text, 'preview': preview}, 'columns': table['columns'], 'row_count': table['row_count'],
                  'stale': table['stale']}
        if not live:
            report['deliveries'] = self.channels.run(dispatch, send=False)
            return report
        values = dict(breach_state=adv['breach_state'], pending_notify=adv['pending_notify'], last_evaluated_at=now, consecutive_failures=0,
                      last_value=json.dumps({'value': outcome['value'], 'at': _iso(now)}))
        if row.muted_until and not muted:
            values['muted_until'] = None
        if adv['fire']:
            values['last_fired_at'] = now
        self._state(row.id, **values)
        deliveries = self.channels.run(dispatch, send=True) if adv['fire'] else []
        failed = [d for d in deliveries if d['state'] in (FAILED, UNKNOWN)]
        self._event(row, trigger, label, fired=adv['fire'], suppressed=adv['suppressed'], value=value, deliveries=deliveries,
                    error_class='delivery_failed' if failed else None, error_message='a channel did not deliver' if failed else None,
                    job_version=job.get('version'))
        report['deliveries'] = deliveries
        return report

    def _subscription(self, row, subject, definition, job, reader, trigger, live) -> dict:
        target = definition['target']
        names = [target['name']] if target['kind'] == 'display' else _dashboard_displays(job, target['name'])
        fmt = definition['format']
        now = self._now()
        attachments, items, lines = [], [], []
        for name in names:
            display = find(job['displays'], name, 'display')
            table = self._table(job, display, reader, definition['filters'])
            item = {'name': name, 'rows': table['row_count'], 'columns': table['columns'], 'stale': table['stale'], 'truncated': table['truncated']}
            allowed = (display.get('result_policy') or {}).get('export') or {}
            if fmt and (not allowed.get('allowed') or fmt not in allowed.get('formats', [])):
                item['status'] = 'export_not_allowed'                       # the policy changed since the subscription was made
            else:
                item['status'] = 'ok'
                if fmt:
                    out = export_result(table['columns'], table['rows'], fmt, f'{job["name"]}-{name}')
                    import base64
                    attachments.append(Attachment(name=name, filename=out['filename'], media_type=out['mime'], format=fmt,
                                                  content=base64.b64decode(out['content_b64'])))
            items.append(item)
            lines.append(f'- {name}: {table["row_count"]} rows' + (' (stale)' if table['stale'] else '') + (' (cut at the row limit)' if table['truncated'] else '')
                         + ('' if item['status'] == 'ok' else ' (not attached: export is no longer allowed)'))
        title = f'{row.name}'
        text = f'{title}\n"{job["name"]}" ({target["kind"]} {target["name"]}) at {_iso(now)}\n' + '\n'.join(lines)
        message = {'schema': 'cdeadmin.bi-job-subscription.v1', 'event': 'subscription.sent', 'subscription': {'id': row.id, 'name': row.name},
                   'job': {'id': row.job_id, 'name': job['name'], 'revision': job['revision'], 'status': job['status']},
                   'target': target, 'sent_at': _iso(now), 'items': items}
        dispatch = Dispatch(subject, definition, str(uuid.uuid4()), title, text, message, attachments=attachments, stamp=now.strftime('%Y%m%dT%H%M%S'))
        report = {'message': {'title': title, 'text': text}, 'items': items, 'would_fire': True}
        if not live:
            report['deliveries'] = self.channels.run(dispatch, send=False)
            return report
        self._state(row.id, last_evaluated_at=now, last_fired_at=now, consecutive_failures=0)
        deliveries = self.channels.run(dispatch, send=True)
        failed = [d for d in deliveries if d['state'] in (FAILED, UNKNOWN)]
        self._event(row, trigger, 'sent', fired=True, value={'items': [{k: i[k] for k in ('name', 'rows', 'status')} for i in items], 'at': _iso(now)},
                    deliveries=deliveries, error_class='delivery_failed' if failed else None,
                    error_message='a channel did not deliver' if failed else None, job_version=job.get('version'))
        report['deliveries'] = deliveries
        return report


class _Unavailable(Exception):
    """A run that could not read its data this time.  ``transient`` ones (a closed connection) do not count towards the automatic pause."""

    def __init__(self, code: str, message: str, *, transient: bool = False):
        super().__init__(message)
        self.code, self.transient = code, transient


__all__ = ['JobDeliveryService', 'normalize_delivery', 'next_run', 'TARGETS', 'SKIPPED', 'DELIVERED']
