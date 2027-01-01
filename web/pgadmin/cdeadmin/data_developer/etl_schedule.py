##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Scheduled, unattended runs (docs/DATA_DEVELOPER.md, DD-ETL, DD-D7, DD-CDC, DD-REP), on the report scheduler's machinery. The service is for a *kind* of subject: a pipeline here, a capture flow and a replication observation in
``schedule_kinds.py``; everything below applies to each unless it says pipeline.

Nothing of cron, lease, claim or credential handling is re-implemented. ``PipelineScheduler`` is the report scheduler service pointed at the pipeline tables (the same shape as
BI alerts'), with its own resolver id and envelope schema, so an envelope of one feature never decrypts for another. A pipeline can touch several registered servers, so a schedule
holds **one delegation per server**: the owner authorises each with an expiry; only the target's carries the occurrences and only the target's may write. A run never uses a
logged-in session's connection: it opens each database from delegated authority.

Safety the schedule adds, because nobody is watching:

* The person types the target database's name to authorise (as a manual run does), and acknowledges what each run does to it: a pipeline that **appends** adds its rows again every
  run; one that **replaces** empties the table every run. A pipeline that is neither is the safe default.
* A schedule is for **one saved version** of a pipeline. If the pipeline is saved again, the schedule pauses (``definition_changed``) and a person authorises the new version.
* An expired or revoked delegation of any server pauses the schedule. A run with an **unknown outcome** pauses it at once and, as for a manual run, the next run is refused until
  a person has looked at the target and settled it. Three failures in a row pause it (``repeated_failures``).
* A schedule runs at most once every five minutes. Instants missed while Studio was not running are not caught up: the report scheduler marks the late ones failed.
* A server reached through a chosen database target cannot be scheduled yet (the delegation keeps the server's own route).
"""

from __future__ import annotations

import json
import time
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Callable, Mapping

from pgadmin.cdeadmin.report_scheduler.models import ReportSchedulerAccessError, ReportSchedulerError
from pgadmin.cdeadmin.report_scheduler.service import (
    DatabaseReportSchedulerRepository, ReportSchedulerService, SCHEDULER_PERMISSIONS, _now,
)
from pgadmin.cdeadmin.report_scheduler.worker import ReportSchedulerWorker


ETL_RESOLVER_ID = 'cdeadmin.delegated-etl-worker'
ETL_AAD_SCHEMA = 'cdeadmin.etl-credential.v1'
ETL_MODELS = {'credential': 'DDEtlCredential', 'delegation': 'DDEtlDelegation', 'occurrence': 'DDEtlOccurrence'}
MIN_INTERVAL_SECONDS = 300
MAX_FAILURES = 3
MAX_DAYS = 365
STATES = {'done': ('delivered', 'finished'), 'failed': ('failed', 'run-failed'), 'unknown': ('outcome_unknown', 'run-unknown')}


class ScheduleRefused(ValueError):
    """The schedule request was not carried out; the message says why and is written to be shown."""


class PipelineScheduler(ReportSchedulerService):
    """The report scheduler, serving pipeline delegations."""

    resolver_id = ETL_RESOLVER_ID
    aad_schema = ETL_AAD_SCHEMA
    credential_model = 'DDEtlCredential'

    def __init__(self, endpoint_service, security_service, key_ring, *, lease_seconds=300, max_lateness_seconds=3600, repository=None, on_expired=None):
        super().__init__(endpoint_service, security_service, None, None, key_ring=key_ring, repository=repository or DatabaseReportSchedulerRepository(ETL_MODELS),
                         lease_seconds=lease_seconds, max_lateness_seconds=max_lateness_seconds)
        self.on_expired = on_expired

    def _permissions(self, row):
        return SCHEDULER_PERMISSIONS | {'data_write'} if getattr(row, 'writes', False) else SCHEDULER_PERMISSIONS

    def delegations_of(self, schedule_id):
        return self.repository.delegation.query.filter_by(schedule_id=schedule_id).all()

    def authorize_server(self, server, schedule, *, primary, writes, expires_in_days):
        """Capture the owner's credentials for one server of the schedule (one delegation per server)."""
        self._require_authority(expires_in_days)
        if server.user_id != schedule.user_id:
            raise ReportSchedulerAccessError('only the owner of a server can authorize unattended runs on it')
        endpoint = server.endpoint_profile
        if endpoint is None:
            raise ReportSchedulerAccessError('this server is not a provider endpoint')

        def find():
            return self.repository.delegation.query.filter_by(schedule_id=schedule.id, endpoint_id=endpoint.id).first()

        def create(now):
            from pgadmin.model import DDEtlDelegation
            row = DDEtlDelegation(id=str(uuid.uuid4()), schedule_id=schedule.id, user_id=schedule.user_id, endpoint_id=endpoint.id, state='active', credential_generation=1,
                                  created_at=now, is_primary=primary, writes=writes)
            row.endpoint = endpoint
            return row

        def fill(row):
            row.is_primary, row.writes = primary, writes
        row = self._delegate(server, find, create, fill, expires_in_days)
        return row, endpoint.id

    def revoke_schedule(self, schedule_id):
        for row in self.delegations_of(schedule_id):
            if row.state == 'active':
                self.repository.revoke(row, _now())

    def runtime(self, delegation):
        """``(provider, context, endpoint payload)`` built from delegated authority."""
        context, payload = self.delegated_workspace(delegation)
        binding = self.endpoint_service.provider_registry.resolve(context)
        return binding.instance, context, payload

    # hooks of the shared enqueue loop
    def _schedule_for(self, row):
        schedule = row.schedule
        if not row.is_primary or schedule is None or schedule.status != 'active':
            raise ReportSchedulerError('schedule is not active')
        return json.loads(schedule.schedule)

    @staticmethod
    def _schedule_base(row, latest):
        anchor = row.schedule.schedule_anchor
        return latest.scheduled_for if latest is not None and latest.scheduled_for > anchor else anchor

    def _expired(self, row):
        if self.on_expired is not None:
            self.on_expired(row.schedule)


class ScheduleRepository:
    """SQLAlchemy store of schedules."""

    def __init__(self):
        from pgadmin.model import db, DDEtlSchedule
        self.db, self.model = db, DDEtlSchedule

    def get(self, owner, subject_id, kind='pipeline'):
        return self.model.query.filter_by(user_id=owner, kind=kind, subject_id=subject_id).first()

    def by_id(self, schedule_id):
        return self.model.query.filter_by(id=schedule_id).first()

    def mine(self, owner):
        return self.model.query.filter_by(user_id=owner).order_by(self.model.name).all()

    def save(self, row):
        self.db.session.add(row)
        self.db.session.commit()
        return row

    def delete(self, row):
        self.db.session.delete(row)
        self.db.session.commit()

    def occurrences(self, schedule_id, limit=20):
        from pgadmin.model import DDEtlDelegation, DDEtlOccurrence
        return DDEtlOccurrence.query.join(DDEtlDelegation).filter(DDEtlDelegation.schedule_id == schedule_id).order_by(DDEtlOccurrence.scheduled_for.desc()).limit(limit).all()


def sides_of(definition: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    """``{server id: {'writes': bool, 'label': name}}`` for every server the pipeline reads or writes; the target's is the one that writes."""
    return sides_from([(definition['source'], False)] + [(s['with_'], False) for s in definition['steps'] if s['op'] in ('join', 'union')] + [(definition['target'], True)])


def sides_from(specs) -> dict[str, dict[str, Any]]:
    """The same for a list of ``(table spec, writes)``."""
    found: dict[str, dict[str, Any]] = {}
    for spec, writes in specs:
        side = spec.get('side') or {}
        try:
            sid = str(int(side.get('sid')))
        except (TypeError, ValueError):
            raise ScheduleRefused('Every table must name a registered server.') from None
        if side.get('database_target_id') not in (None, '', 'cdeadmin-server-scope'):
            raise ScheduleRefused('%s is reached through a chosen database. A schedule keeps each server\'s own route, so this cannot be scheduled yet.' % (spec.get('label') or 'A database'))
        entry = found.setdefault(sid, {'writes': False, 'label': spec.get('label') or sid})
        entry['writes'] = entry['writes'] or writes
    return found


def check_schedule(schedule: Any, now: datetime | None = None) -> dict[str, str]:
    if not isinstance(schedule, dict) or set(schedule) - {'expression', 'timezone'} or not isinstance(schedule.get('expression'), str) or not isinstance(schedule.get('timezone'), str):
        raise ScheduleRefused('A schedule is a five-field cron expression and a time zone.')
    value = {'expression': schedule['expression'].strip(), 'timezone': schedule['timezone'].strip()}
    try:
        later = PipelineScheduler.next_instants(value, now or _now(), 2)
    except ReportSchedulerError as error:
        raise ScheduleRefused(str(error)) from None
    except Exception:  # noqa: BLE001
        raise ScheduleRefused('The schedule expression or time zone is not valid.') from None
    if (later[1] - later[0]).total_seconds() < MIN_INTERVAL_SECONDS:
        raise ScheduleRefused('A pipeline runs at most once every %d minutes.' % (MIN_INTERVAL_SECONDS // 60))
    return value


class PipelineKind:
    """What a pipeline schedule needs from the pipeline store: the saved pipeline, its servers, what must be acknowledged and how a run is made. Other kinds (capture, replication) have the same shape."""

    name = 'pipeline'
    noun = 'pipeline'

    def __init__(self, pipelines: Callable[[], Any], runner: Callable[..., dict]):
        self.pipelines, self.runner = pipelines, runner

    def lookup(self, owner, subject_id):
        found = self.pipelines().pipeline(owner, subject_id)
        if found is None:
            return None
        d = found['definition']
        mode = d['target']['mode']
        needs = {}
        if mode == 'replace':
            needs['replace'] = 'Every run replaces every row of %s. Confirm that to schedule it.' % d['target']['table']
        if mode == 'append':
            needs['append'] = 'This pipeline appends, so every run adds its rows again. Confirm that to schedule it.'
        return {'version': found['version'], 'name': d.get('name') or subject_id, 'sides': sides_of(d), 'primary': str(int(d['target']['side']['sid'])), 'confirm': d['target']['label'], 'needs': needs}

    def run(self, owner, subject_id, version, name, trigger):
        store = self.pipelines()
        found = store.pipeline(owner, subject_id)
        return self.runner(owner, store, subject_id, found['version'], found['definition'], trigger)


class ScheduleService:
    """Authorising, pausing, resuming and running the schedules of one kind of subject. The scheduler (report scheduler machinery), the schedule store and the kind are injected."""

    def __init__(self, scheduler, repository, kind, resolver_for: Callable[..., Callable], clock: Callable[[], datetime] = _now):
        self.scheduler, self.repository, self.kind, self.resolver_for, self.clock = scheduler, repository, kind, resolver_for, clock
        self.noun = kind.noun
        self.on_change: Callable | None = None                                                                         # (row, removed) after a schedule changes: the attention feed hears of it

    # authorising ------------------------------------------------------------------------------------------------------------------------------
    def authorize(self, owner: int, subject_id: str, schedule: Any, days: Any, acknowledged: Any, typed: Any, server_for: Callable[[int], Any], name: Any = None) -> dict[str, Any]:
        found = self.kind.lookup(owner, subject_id)
        if found is None:
            raise ScheduleRefused('That %s was not found. Save it first.' % self.noun)
        if found.get('refuse'):
            raise ScheduleRefused(found['refuse'])
        value = check_schedule(schedule, self.clock())
        if isinstance(days, bool) or not isinstance(days, int) or not 1 <= days <= MAX_DAYS:
            raise ScheduleRefused('Authorise for 1 to %d days.' % MAX_DAYS)
        if found['confirm'] is not None and str(typed or '') != found['confirm']:
            raise ScheduleRefused('Type the name of the target database exactly to confirm: %s.' % found['confirm'])
        ack = acknowledged if isinstance(acknowledged, dict) else {}
        for key, message in found['needs'].items():
            if ack.get(key) is not True:
                raise ScheduleRefused(message)
        servers = found['sides']
        records = {}
        for sid in servers:
            server = server_for(int(sid))
            if server is None or getattr(server, 'user_id', None) != owner:
                raise ScheduleRefused('%s is not a server of yours. Only the owner of a server can authorise unattended runs on it.' % servers[sid]['label'])
            records[sid] = server
        now = self.clock()
        row = self.repository.get(owner, subject_id, self.kind.name)
        new = row is None
        if new:
            from pgadmin.model import DDEtlSchedule
            row = DDEtlSchedule(id=str(uuid.uuid4()), user_id=owner, kind=self.kind.name, subject_id=subject_id, created_at=now, consecutive_failures=0)
        row.name, row.subject_version, row.schedule, row.status, row.pause_reason, row.paused_at = (str(name).strip()[:200] if isinstance(name, str) and name.strip() else found['name']), found['version'], json.dumps(value), 'active', None, None
        row.schedule_anchor, row.updated_at, row.consecutive_failures = now, now, 0
        row.acknowledged, row.servers = json.dumps({key: True for key in found['needs']}), json.dumps({})
        self.repository.save(row)
        mapping = {}
        try:
            for sid, server in records.items():
                delegation, endpoint_id = self.scheduler.authorize_server(server, row, primary=sid == found['primary'], writes=servers[sid]['writes'], expires_in_days=days)
                mapping[sid] = endpoint_id
        except Exception:
            self.scheduler.revoke_schedule(row.id)
            if new:
                self.repository.delete(row)
            raise
        row.servers = json.dumps(mapping)
        self.repository.save(row)
        return self.present(row)

    # state changes ----------------------------------------------------------------------------------------------------------------------------
    def _mine(self, owner, subject_id):
        row = self.repository.get(owner, subject_id, self.kind.name)
        if row is None:
            raise ScheduleRefused('That %s has no schedule.' % self.noun)
        return row

    def pause(self, owner, subject_id, reason='paused_by_owner'):
        row = self._mine(owner, subject_id)
        self._pause(row, reason)
        return self.present(row)

    def _pause(self, row, reason):
        row.status, row.pause_reason, row.paused_at, row.updated_at = 'paused', reason, self.clock(), self.clock()
        self.repository.save(row)
        self._changed(row)

    def _changed(self, row, removed=False):
        if self.on_change is not None:
            self.on_change(row, removed)

    def resume(self, owner, subject_id):
        row = self._mine(owner, subject_id)
        if row.status == 'active':
            return self.present(row)
        now = self.clock()
        problem = self.blocked(row, now)
        if problem:
            raise ScheduleRefused(problem)
        row.status, row.pause_reason, row.paused_at, row.schedule_anchor, row.updated_at, row.consecutive_failures = 'active', None, None, now, now, 0
        self.repository.save(row)
        self._changed(row)
        return self.present(row)

    def revoke(self, owner, subject_id):
        row = self._mine(owner, subject_id)
        self.scheduler.revoke_schedule(row.id)
        self._pause(row, 'revoked')
        return self.present(row)

    def remove(self, owner, subject_id):
        row = self._mine(owner, subject_id)
        self.scheduler.revoke_schedule(row.id)
        self.repository.delete(row)
        self._changed(row, True)
        return {'removed': True}

    def blocked(self, row, now) -> str | None:
        """Why this schedule cannot run now, or None."""
        found = self.kind.lookup(row.user_id, row.subject_id)
        if found is None:
            return 'The %s no longer exists.' % self.noun
        if found['version'] != row.subject_version:
            return 'The %s was saved again after it was scheduled. Authorise the new version.' % self.noun
        wanted = set(json.loads(row.servers).values())
        have = {d.endpoint_id: d for d in self.scheduler.delegations_of(row.id)}
        for endpoint_id in wanted:
            d = have.get(endpoint_id)
            if d is None or d.state != 'active' or d.expires_at <= now:
                return 'The authority to run unattended on one of its servers has expired or was revoked. Authorise again.'
        if not wanted:
            return 'Nothing is authorised yet.'
        return None

    # running ----------------------------------------------------------------------------------------------------------------------------------
    def run_delegated(self, delegation, *, trigger='schedule', heartbeat: Callable | None = None) -> dict[str, Any]:
        """Run one scheduled subject from delegated authority and say how it ended: ``{'state', 'phase', 'error_code', 'run_id'}``."""
        row = delegation.schedule
        now = self.clock()
        if row is None or row.status != 'active':
            return {'state': 'failed', 'phase': 'paused', 'error_code': 'SchedulePaused', 'run_id': None}
        problem = self.blocked(row, now)
        if problem:
            self._pause(row, 'definition_changed' if 'saved again' in problem else 'delegation_expired' if 'expired' in problem else 'subject_missing')
            return {'state': 'failed', 'phase': 'refused', 'error_code': 'ScheduleRefused', 'run_id': None}
        error, result = None, None
        try:
            with self.resolver_for(row):
                result = self.kind.run(row.user_id, row.subject_id, row.subject_version, row.name, trigger)
        except Exception as caught:  # noqa: BLE001 - the refusals are written to be shown; anything else is named by class only
            error = str(caught)[:300] if type(caught).__name__ in SHOWN or isinstance(caught, ScheduleRefused) else type(caught).__name__
        state = result['state'] if result else 'failed'
        row.last_state, row.last_run_at, row.updated_at = state, self.clock(), self.clock()
        row.consecutive_failures = 0 if state == 'done' else row.consecutive_failures + 1
        self.repository.save(row)
        if result and result.get('pause'):
            self._pause(row, result['pause'])
        elif state == 'unknown' or (error and 'unknown outcome' in error):
            self._pause(row, 'outcome_unknown')
        elif state != 'done' and row.consecutive_failures >= MAX_FAILURES:
            self._pause(row, 'repeated_failures')
        self._changed(row)
        mapped, phase = STATES.get(state, ('failed', 'run-failed'))
        return {'state': mapped, 'phase': phase, 'error_code': error and error[:120], 'run_id': (result or {}).get('run')}

    # presenting -------------------------------------------------------------------------------------------------------------------------------
    def present(self, row) -> dict[str, Any]:
        now = self.clock()
        delegations = self.scheduler.delegations_of(row.id)
        schedule = json.loads(row.schedule)
        later = []
        if row.status == 'active':
            try:
                later = [t.isoformat() + 'Z' for t in PipelineScheduler.next_instants(schedule, now, 3)]
            except Exception:  # noqa: BLE001
                later = []
        return {'id': row.id, 'kind': row.kind, 'subject_id': row.subject_id, 'subject_version': row.subject_version, 'schedule': schedule, 'status': row.status, 'pause_reason': row.pause_reason,
                'consecutive_failures': row.consecutive_failures, 'last_state': row.last_state, 'last_run_at': row.last_run_at and row.last_run_at.isoformat() + 'Z', 'next': later,
                'acknowledged': json.loads(row.acknowledged),
                'servers': [{'endpoint_id': d.endpoint_id, 'primary': bool(d.is_primary), 'writes': bool(d.writes), 'state': d.state, 'expires_at': d.expires_at.isoformat() + 'Z',
                             'unattended': d.state == 'active' and d.expires_at > now} for d in delegations],
                'occurrences': [{'scheduled_for': o.scheduled_for.isoformat() + 'Z', 'state': o.state, 'phase': o.phase, 'run_id': o.run_id, 'error': o.error_type}
                                for o in self.repository.occurrences(row.id)]}

    def get(self, owner, subject_id):
        row = self.repository.get(owner, subject_id, self.kind.name)
        return None if row is None else self.present(row)

    def run_now(self, owner, subject_id) -> dict[str, Any]:
        """Queue one occurrence now and run it as the worker would."""
        row = self._mine(owner, subject_id)
        if row.status != 'active':
            raise ScheduleRefused('The schedule is paused (%s). Resume it first.' % (row.pause_reason or 'paused'))
        primary = next((d for d in self.scheduler.delegations_of(row.id) if d.is_primary and d.state == 'active'), None)
        if primary is None:
            raise ScheduleRefused('The main server has no active authority. Authorise again.')
        now = self.clock()
        occurrence, created = self.scheduler.repository.enqueue(primary.id, now)
        if not created:
            raise ScheduleRefused('A run was queued for this instant already. Try again in a moment.')
        claim = self.scheduler.claim('run-now:%s' % owner, occurrence.id)
        if claim is None:
            raise ScheduleRefused('The run could not be claimed.')
        worker = PipelineWorker(self.scheduler, {self.kind.name: self})
        state = worker.run_claimed(*claim)
        return {'state': state, **self.present(self._mine(owner, subject_id))}


SHOWN = {'PipelineRefused', 'StoreRefused', 'CaptureRefused', 'MaskedCopyRefused', 'PlanRefused'}      # refusals written to be shown


class PipelineWorker(ReportSchedulerWorker):
    """Runs claimed pipeline occurrences; claim, lease and recovery are the report scheduler's."""

    def __init__(self, scheduler, services, *, poll_interval=0.1, max_polls=600):
        super().__init__(scheduler, None, None, None, None, poll_interval=poll_interval, max_polls=max_polls)
        self.services = services                                                                                     # kind name -> ScheduleService

    def _execute(self, occurrence, token):
        delegation = occurrence.delegation
        trigger = 'run_now' if (occurrence.claimed_by or '').startswith('run-now:') else 'schedule'
        self._require_not_cancelled(occurrence.id)
        self.scheduler.transition(occurrence.id, token, 'executing', 'executing', progress=json.dumps({'completed': 0, 'total': 1}))                 # from here a lost claim is unknown
        outcome = self.services[delegation.schedule.kind].run_delegated(delegation, trigger=trigger)
        values = {'run_id': outcome.get('run_id')}
        if outcome.get('error_code'):
            values['error_type'] = outcome['error_code']
        self.scheduler.transition(occurrence.id, token, outcome['state'], outcome['phase'], progress=json.dumps({'completed': 1, 'total': 1}), **values)
        return outcome['state']


def delegated_resolver(scheduler, schedule) -> Callable:
    """``resolve(side, writing)`` for a scheduled run: each side is opened from the delegation of its server, and writes only where that delegation may write."""
    from .host import MaskedCopyRefused
    from .routes import engine_of
    servers = json.loads(schedule.servers)
    by_endpoint = {d.endpoint_id: d for d in scheduler.delegations_of(schedule.id)}

    def resolve(side, writing):
        endpoint_id = servers.get(str(side.get('sid')))
        delegation = by_endpoint.get(endpoint_id)
        if delegation is None:
            raise MaskedCopyRefused('That server is not authorised for this schedule.')
        if writing and not delegation.writes:
            raise MaskedCopyRefused('That server is authorised for reading only.')
        try:
            provider, _context, payload = scheduler.runtime(delegation)
        except Exception:  # noqa: BLE001 - say what to do, never what the driver said
            raise MaskedCopyRefused('The authority to run unattended on this server is no longer valid. Authorise again.') from None
        engine = engine_of(provider)
        if engine is None:
            raise MaskedCopyRefused('This engine cannot be used by a pipeline yet.')
        try:
            provider.permissions.require('data_write' if writing else 'data_read', 'resource')
            if writing:
                provider.permissions.require('execute')
        except Exception:  # noqa: BLE001
            raise MaskedCopyRefused('The delegated authority does not allow this on that server.') from None
        return provider, payload['route'], engine, side.get('schema') or None
    return resolve
