##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Schedules and event triggers for reports (docs/REPORTING.md section 9, RP-D5, RP-D14, RP-D28, RP-D31 decision 7).

A **schedule** makes a draft on a cron schedule in its own time zone (default: the person's); an **event trigger** makes a draft when a named event arrives
(the first is ``incident_resolved``). Both run the template **as the person who set them up** (the owner), with that person's access, and produce a **draft
only**: nothing leaves by itself. The one exception (RP-D14) needs three things together: the template is marked ``automatic_send``, an administrator has switched
on automatic outward delivery (``CDEADMIN_REPORT_AUTO_DELIVERY``, off by default) and the report has been signed off by everyone it names; then, and only
then, ``auto_send`` reviews and sends with the schedule's delivery settings, as a send like any other (logged, idempotent).

* **Relative periods.** A parameter of type ``period`` may be given as ``last_week`` (the previous calendar week, Monday to Sunday), ``last_month``, ``yesterday``,
  ``last_7_days`` or ``last_30_days``, worked out in the schedule's time zone when it runs and written as ``YYYY-MM-DD to YYYY-MM-DD``.
* **A missed schedule** (the application was closed) runs once when it next starts, marked ``late``, never once per missed time.
* **Unreviewed drafts** a schedule made are kept; those older than 90 days are listed for the person to delete and are never removed automatically.
* **Events.** ``emit`` matches an event with the enabled event triggers by their filters (severity, project, connection or asset); the draft goes to the person the
  event names (the incident owner, else the project owner), else to the person who set the trigger up. The incident record (``work_store/incidents.py``) raises ``incident_resolved`` when an incident is resolved,
  through ``emit``.
"""

from __future__ import annotations

import json
import threading
from datetime import date, datetime, timedelta, timezone
from typing import Any, Callable, Mapping

from pgadmin.cdeadmin.design_store.identifiers import uuid7

from .store import ReportStoreConflict, ReportStoreError, ReportStoreForbidden, ReportStoreNotFound, ReportTemplates, _stamp, _user

KINDS = ('schedule', 'event')
MODES = ('draft', 'send')
EVENTS = ('incident_resolved',)
RELATIVE = ('last_week', 'last_month', 'yesterday', 'last_7_days', 'last_30_days')
STALE_DRAFT_DAYS = 90
MIN_INTERVAL_MINUTES = 15
MAX_SCHEDULES = 200
DEFAULT_GRACE_MINUTES = 60


def _zone(name: str | None):
    import zoneinfo
    try:
        return zoneinfo.ZoneInfo(name or 'UTC')
    except (zoneinfo.ZoneInfoNotFoundError, ValueError):
        raise ReportStoreError('%r is not a time zone.' % (name,)) from None


def resolve_period(token: str, now: datetime, zone_name: str | None) -> str:
    """``last_week`` and the others, worked out in the zone, as ``YYYY-MM-DD to YYYY-MM-DD``."""
    today = now.astimezone(_zone(zone_name)).date()
    if token == 'yesterday':
        start = end = today - timedelta(days=1)
    elif token == 'last_7_days':
        start, end = today - timedelta(days=7), today - timedelta(days=1)
    elif token == 'last_30_days':
        start, end = today - timedelta(days=30), today - timedelta(days=1)
    elif token == 'last_week':
        monday = today - timedelta(days=today.weekday())
        start, end = monday - timedelta(days=7), monday - timedelta(days=1)
    elif token == 'last_month':
        first = today.replace(day=1)
        end = first - timedelta(days=1)
        start = end.replace(day=1)
    else:
        raise ReportStoreError('A relative period is one of: %s.' % ', '.join(RELATIVE))
    return '%s to %s' % (start.isoformat(), end.isoformat())


def next_run(cron: str, zone_name: str | None, after: datetime) -> datetime:
    from croniter import croniter
    zone = _zone(zone_name)
    return croniter(cron, after.astimezone(zone)).get_next(datetime).astimezone(timezone.utc)


def _validate_cron(cron: Any, zone_name: str | None) -> str:
    from croniter import croniter
    if not isinstance(cron, str) or len(cron.split()) != 5 or not croniter.is_valid(cron):
        raise ReportStoreError('A schedule is five cron fields, for example "0 7 * * 1" for Monday at 07:00.')
    first = croniter(cron, datetime(2026, 1, 1, tzinfo=_zone(zone_name)))
    a, b = first.get_next(datetime), first.get_next(datetime)
    if (b - a) < timedelta(minutes=MIN_INTERVAL_MINUTES):
        raise ReportStoreError('A report schedule runs at most every %d minutes.' % MIN_INTERVAL_MINUTES)
    return cron.strip()


class Schedules:
    def __init__(self, store: ReportTemplates, *, auto_delivery: bool = False):
        self.store, self.auto_delivery = store, bool(auto_delivery)
        self._clock = store._clock

    # -- reading -------------------------------------------------------------------------------------------------------------------------------------------------
    @staticmethod
    def _present(row) -> dict[str, Any]:
        definition = json.loads(row['definition'])
        return {'id': row['id'], 'name': row['name'], 'template_id': row['template_id'], 'owner_id': row['owner_id'], 'kind': row['kind'], 'enabled': bool(row['enabled']),
                'next_run_at': row['next_run_at'], 'last_run_at': row['last_run_at'], 'last_outcome': row['last_outcome'], 'revision': row['revision'], 'definition': definition}

    def _row(self, conn, schedule_id):
        row = conn.execute('SELECT * FROM report_schedule WHERE id = ?', (schedule_id,)).fetchone()
        if row is None or row['deleted_at']:
            raise ReportStoreNotFound('That schedule does not exist.')
        return row

    def list(self) -> list[dict[str, Any]]:
        return self.store._run(lambda c: [self._present(r) for r in c.execute('SELECT * FROM report_schedule WHERE deleted_at IS NULL ORDER BY name').fetchall()])

    def get(self, schedule_id: str) -> dict[str, Any]:
        return self.store._run(lambda c: self._present(self._row(c, schedule_id)))

    def options(self) -> dict[str, Any]:
        return {'kinds': list(KINDS), 'events': list(EVENTS), 'relative_periods': list(RELATIVE), 'min_interval_minutes': MIN_INTERVAL_MINUTES,
                'send_after_signoff': {'available': self.auto_delivery, 'reason': None if self.auto_delivery else
                                       'Automatic outward delivery is switched off on this server (CDEADMIN_REPORT_AUTO_DELIVERY): a scheduled report is only a draft awaiting review.'}}

    # -- defining ------------------------------------------------------------------------------------------------------------------------------------------------
    def _definition(self, raw: Mapping, template: dict) -> dict[str, Any]:
        if not isinstance(raw, Mapping):
            raise ReportStoreError('The schedule is not valid.')
        kind = raw.get('kind')
        if kind not in KINDS:
            raise ReportStoreError('A trigger is a schedule or an event.')
        mode = raw.get('mode', 'draft')
        if mode not in MODES:
            raise ReportStoreError('A scheduled report makes a draft or is sent after sign-off.')
        if mode == 'send' and not (self.auto_delivery and template.get('automatic_send')):
            raise ReportStoreForbidden('Sending after sign-off needs the template marked for automatic sending and automatic outward delivery switched on by an administrator.')
        zone_name = raw.get('time_zone') or 'UTC'
        _zone(zone_name)
        params = raw.get('parameters') or {}
        keys = {p['key']: p for p in template['parameters']}
        if not isinstance(params, Mapping) or any(k not in keys for k in params):
            raise ReportStoreError('The template has no such parameter.')
        for key, value in params.items():
            if isinstance(value, Mapping):
                if set(value) != {'relative'} or value['relative'] not in RELATIVE:
                    raise ReportStoreError('A relative period is one of: %s.' % ', '.join(RELATIVE))
            elif not isinstance(value, str) or len(value) > 200:
                raise ReportStoreError('A parameter value is text of at most 200 characters.')
        out: dict[str, Any] = {'kind': kind, 'mode': mode, 'time_zone': zone_name, 'parameters': dict(params),
                               'late_grace_minutes': int(raw.get('late_grace_minutes') or DEFAULT_GRACE_MINUTES), 'delivery': raw.get('delivery') or {}}
        if kind == 'schedule':
            out['cron'] = _validate_cron(raw.get('cron'), zone_name)
        else:
            event = raw.get('event')
            if event not in EVENTS:
                raise ReportStoreError('An event is one of: %s.' % ', '.join(EVENTS))
            filters = raw.get('filters') or {}
            if not isinstance(filters, Mapping) or set(filters) - {'severity', 'project', 'connection', 'asset'}:
                raise ReportStoreError('An event is filtered by severity, project, connection or asset.')
            out['event'], out['filters'] = event, {k: ([str(x) for x in v] if isinstance(v, list) else str(v)) for k, v in filters.items() if v}
        if mode == 'send' and not out['delivery']:
            raise ReportStoreError('Say how the report is sent (the channel and the recipients).')
        return out

    def create(self, user_id, name: str, template_id: str, raw: Mapping) -> dict[str, Any]:
        user_id = _user(user_id)
        if not isinstance(name, str) or not name.strip() or len(name) > 120 or '\n' in name:
            raise ReportStoreError('A schedule name is one line of at most 120 characters.')
        template = self.store.get(template_id)['template']
        definition = self._definition(raw, template)
        now = self._clock()
        schedule_id = uuid7()
        nxt = _stamp(next_run(definition['cron'], definition['time_zone'], now)) if definition['kind'] == 'schedule' else None

        def write(conn):
            if conn.execute('SELECT COUNT(*) FROM report_schedule WHERE deleted_at IS NULL').fetchone()[0] >= MAX_SCHEDULES:
                raise ReportStoreError('There are already %d schedules.' % MAX_SCHEDULES)
            conn.execute('INSERT INTO report_schedule (id, name, template_id, owner_id, kind, enabled, next_run_at, last_run_at, last_outcome, revision, definition) '
                         'VALUES (?, ?, ?, ?, ?, 1, ?, NULL, NULL, 1, ?)', (schedule_id, name.strip(), template_id, user_id, definition['kind'], nxt, json.dumps(definition, sort_keys=True)))
        self.store._run(write, write=True)
        return self.get(schedule_id)

    def update(self, user_id, schedule_id: str, expected_revision: int, *, name: str | None = None, raw: Mapping | None = None, enabled: bool | None = None) -> dict[str, Any]:
        user_id = _user(user_id)

        def write(conn):
            row = self._row(conn, schedule_id)
            if row['revision'] != expected_revision:
                raise ReportStoreConflict('This schedule changed since you read it (now revision %d).' % row['revision'])
            if row['owner_id'] != user_id:
                raise ReportStoreForbidden('A schedule is changed by the person who set it up.')
            definition = json.loads(row['definition'])
            template = self.store.get(row['template_id'])['template']
            if raw is not None:
                definition = self._definition(raw, template)
            on = bool(row['enabled']) if enabled is None else bool(enabled)
            nxt = row['next_run_at']
            if definition['kind'] == 'schedule' and (raw is not None or (enabled and not row['enabled'])):
                nxt = _stamp(next_run(definition['cron'], definition['time_zone'], self._clock()))
            if not on:
                nxt = None
            conn.execute('UPDATE report_schedule SET name = ?, enabled = ?, next_run_at = ?, revision = ?, definition = ? WHERE id = ?',
                         ((name or row['name']).strip(), 1 if on else 0, nxt, row['revision'] + 1, json.dumps(definition, sort_keys=True), schedule_id))
        self.store._run(write, write=True)
        return self.get(schedule_id)

    def delete(self, user_id, schedule_id: str, expected_revision: int) -> dict[str, Any]:
        user_id = _user(user_id)

        def write(conn):
            row = self._row(conn, schedule_id)
            if row['revision'] != expected_revision:
                raise ReportStoreConflict('This schedule changed since you read it (now revision %d).' % row['revision'])
            if row['owner_id'] != user_id:
                raise ReportStoreForbidden('A schedule is deleted by the person who set it up.')
            conn.execute('UPDATE report_schedule SET deleted_at = ?, enabled = 0, next_run_at = NULL WHERE id = ?', (_stamp(self._clock()), schedule_id))
        self.store._run(write, write=True)
        return {'deleted': schedule_id}

    # -- running -----------------------------------------------------------------------------------------------------------------------------------------------------
    def due(self, now: datetime | None = None) -> list[dict[str, Any]]:
        now = now or self._clock()
        stamp = _stamp(now)
        return self.store._run(lambda c: [self._present(r) for r in c.execute(
            "SELECT * FROM report_schedule WHERE deleted_at IS NULL AND enabled = 1 AND kind = 'schedule' AND next_run_at IS NOT NULL AND next_run_at <= ? ORDER BY next_run_at", (stamp,)).fetchall()])

    def _parameters(self, definition: Mapping, when: datetime) -> dict[str, str]:
        return {key: (resolve_period(value['relative'], when, definition['time_zone']) if isinstance(value, Mapping) else value) for key, value in definition['parameters'].items()}

    def run(self, schedule_id: str, generate: Callable[[int, str, dict, str], dict], *, event: Mapping | None = None, now: datetime | None = None) -> dict[str, Any]:
        """Make the draft now. ``generate(owner_id, template_id, parameters, name)`` generates the report as the owner and returns it (a dict with ``id`` and
        ``revision``). A failure is recorded as the outcome and does not stop other schedules."""
        now = now or self._clock()
        found = self.get(schedule_id)
        definition = found['definition']
        owner = found['owner_id']
        if event is not None:
            owner = int(event.get('incident_owner') or event.get('project_owner') or owner)
        late = False
        if found['kind'] == 'schedule' and found['next_run_at']:
            scheduled = datetime.strptime(found['next_run_at'], '%Y-%m-%dT%H:%M:%SZ').replace(tzinfo=timezone.utc)
            late = (now - scheduled) > timedelta(minutes=definition.get('late_grace_minutes', DEFAULT_GRACE_MINUTES))
        outcome, report = 'ok', None
        try:
            name = '%s, scheduled%s' % (self.store.get(found['template_id'])['template']['name'], ' (late)' if late else '')
            parameters = self._parameters(definition, now)
            if event is not None and event.get('incident'):
                parameters['incident'] = str(event['incident'])          # the incident that was resolved: the report's timeline source reads it
            report = generate(owner, found['template_id'], parameters, name)
        except Exception as error:  # noqa: BLE001 - recorded by class: the message may hold a value
            outcome = 'failed: %s' % type(error).__name__

        def write(conn):
            nxt = None
            if found['kind'] == 'schedule' and found['enabled']:
                nxt = _stamp(next_run(definition['cron'], definition['time_zone'], now))
            conn.execute('UPDATE report_schedule SET last_run_at = ?, last_outcome = ?, next_run_at = ?, revision = revision + 1 WHERE id = ?',
                         (_stamp(now), (outcome + (' (late)' if late and outcome == 'ok' else ''))[:20], nxt, schedule_id))
        self.store._run(write, write=True)
        return {'schedule_id': schedule_id, 'outcome': outcome, 'late': late, 'report_id': (report or {}).get('id'), 'owner_id': owner}

    def tick(self, generate, now: datetime | None = None) -> list[dict[str, Any]]:
        """Run every schedule that is due. A schedule missed several times runs once (its next time is worked out from now)."""
        return [self.run(s['id'], generate, now=now) for s in self.due(now)]

    def emit(self, event: str, payload: Mapping, generate, now: datetime | None = None) -> list[dict[str, Any]]:
        """An event arrived: make a draft for each enabled trigger it matches. ``payload`` may hold ``severity``, ``project``, ``connection``, ``asset``,
        ``incident_owner`` and ``project_owner``."""
        if event not in EVENTS:
            raise ReportStoreError('An event is one of: %s.' % ', '.join(EVENTS))
        out = []
        for found in self.list():
            if found['kind'] != 'event' or not found['enabled'] or found['definition'].get('event') != event:
                continue
            filters = found['definition'].get('filters') or {}
            if all(str(payload.get(k, '')) in ([str(x) for x in v] if isinstance(v, list) else [str(v)]) for k, v in filters.items()):
                out.append(self.run(found['id'], generate, event=payload, now=now))
        return out

    # -- drafts left behind ------------------------------------------------------------------------------------------------------------------------------------------
    def stale_drafts(self, now: datetime | None = None) -> list[dict[str, Any]]:
        """Reports a schedule made that nobody reviewed for 90 days: listed for the person to delete, never removed automatically."""
        cutoff = _stamp((now or self._clock()) - timedelta(days=STALE_DRAFT_DAYS))
        return self.store._run(lambda c: [{'id': r['id'], 'name': r['name'], 'status': r['status'], 'created_at': r['created_at'], 'owner_id': r['owner_id']} for r in c.execute(
            "SELECT id, name, status, created_at, owner_id FROM report WHERE deleted_at IS NULL AND status IN ('WIP', 'DRAFT') AND created_at < ? AND name LIKE '%, scheduled%' "
            'ORDER BY created_at', (cutoff,)).fetchall()])


def auto_send(reports, sender, schedules: Schedules, report_id: str, *, request_key: str | None = None) -> dict[str, Any] | None:
    """After the last approver signs: send a scheduled report that is marked for it (RP-D14). Returns the send, or ``None`` when any of the conditions is not met."""
    report = reports.get(report_id)
    if not schedules.auto_delivery or report['status'] != 'APPROVED' or not report['template'].get('automatic_send'):
        return None
    for found in schedules.list():
        if found['definition'].get('mode') == 'send' and found['template_id'] == report['template_id'] and found['enabled']:
            delivery = dict(found['definition']['delivery'])
            review = sender.preview(report_id, delivery)
            if not review['ok']:
                return {'sent': False, 'problems': review['problems']}
            return sender.send(found['owner_id'], report_id, dict(delivery, digest=review['digest']), can_send=True, request_key=request_key or 'auto-%s' % report_id[:30])
    return None


class ReportScheduler:
    """Wakes every ``tick_seconds`` and runs what is due, while the application is open (like the Analytics refresh scheduler)."""

    def __init__(self, schedules: Schedules, generate, *, tick_seconds: float = 60.0, on_error: Callable | None = None, housekeeping: Callable[[], Any] | None = None):
        self.schedules, self.generate, self.tick_seconds = schedules, generate, tick_seconds
        self.housekeeping, self._housekept = housekeeping, None
        self.on_error = on_error or (lambda *a: None)
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return

        def loop():
            while not self._stop.wait(self.tick_seconds):
                try:
                    self.schedules.tick(self.generate)
                except Exception as error:  # noqa: BLE001
                    self.on_error(error)
                today = datetime.now(timezone.utc).date()
                if self.housekeeping is not None and self._housekept != today:       # once a day: the send log older than its retention
                    self._housekept = today
                    try:
                        self.housekeeping()
                    except Exception as error:  # noqa: BLE001
                        self.on_error(error)
        self._stop.clear()
        self._thread = threading.Thread(target=loop, name='report-scheduler', daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
