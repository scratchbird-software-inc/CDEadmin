##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""The data a report block may read (docs/REPORTING.md RP-TPL-05): each source kind, read as the person generating the report.

``ReportSources`` is the one data provider and chart provider a generation uses. It reads only what the person may already read (RP-D8) and says so
in the words of the gap when it cannot (``NoAccess``, ``SourceUnavailable``). The kinds:

* ``assets``: a Project Manager asset type (Name, Status and each field).
* ``display``: an Analytics display, through the same result policy, filters and aggregation the display itself uses (``bi_jobs.runner.display_table``),
  so the numbers equal what Analytics shows; a chart block draws that display (``charts.py``).
* ``journal``: the person's own activity journal for the last N days, optionally one category (``query``, ``operation``, ``job``, ``report``...).
* ``health``: a Health Reporter report over the last N days: ``availability`` (time in each state per monitored object, scheduled downtime kept apart,
  unknown time not counted as up) or ``alerts`` (hard state changes and flapping, newest first). The same code the Health Reporter's own reports run.
* ``connections``: the person's registered connections with their engine and state.
* ``principals``: the users and roles of a registered server, from the Security Manager's reading (not for a server that is managed through its own
  provider's Security Manager, nor for an embedded file engine, which has no principals; the gap says which).
* ``sample``: the template's own sample data (read by the preview and generation without a provider).

The adapters that need the running application are handed in as functions, so this module is tested without one.
"""

from __future__ import annotations

import datetime
from typing import Any, Callable, Mapping

from . import charts as chart_module
from .preview import NoAccess, SourceUnavailable

MAX_ROWS = 5000


class ReportSources:
    def __init__(self, *, assets: Callable[[Mapping], tuple[list[str], list[list[Any]]]] | None = None,
                 display: Callable[[str, str], tuple[Mapping, list[str], list[list[Any]]]] | None = None,
                 journal: Callable[[int, str | None], list[Mapping]] | None = None,
                 connections: Callable[[], list[Mapping]] | None = None,
                 principals: Callable[[int], Mapping] | None = None,
                 health: Callable[[str, int], tuple[list[str], list[list[Any]]]] | None = None,
                 incidents: Callable[..., tuple[list[str], list[list[Any]]]] | None = None,
                 backup: Callable[[str, int], tuple[list[str], list[list[Any]]]] | None = None,
                 clock: Callable[[], datetime.datetime] | None = None):
        self._assets, self._display, self._journal, self._connections, self._principals = assets, display, journal, connections, principals
        self._health, self._incidents, self._backup = health, incidents, backup
        self._clock = clock or (lambda: datetime.datetime.now(datetime.timezone.utc))
        self._displays: dict[tuple[str, str], Mapping] = {}

    # -- the data provider ---------------------------------------------------------------------------------------------------------------------------------------
    def provider(self, source: Mapping) -> tuple[list[str], list[list[Any]]]:
        kind = source.get('kind')
        reader = {'assets': self._read_assets, 'display': self._read_display, 'journal': self._read_journal, 'connections': self._read_connections,
                  'principals': self._read_principals, 'health': self._read_health, 'incidents': self._read_incidents, 'backup': self._read_backup}.get(kind)
        if reader is None:
            raise SourceUnavailable('this kind of source is not available to reports')
        columns, rows = reader(source)
        return columns, rows[:MAX_ROWS]

    def _need(self, function, what):
        if function is None:
            raise SourceUnavailable('%s are not available here' % what)
        return function

    def _read_assets(self, source):
        return self._need(self._assets, 'Project Manager assets')(source)

    def _read_display(self, source):
        job_id, name = source['job_id'], source['display']
        definition, columns, rows = self._need(self._display, 'Analytics displays')(job_id, name)
        self._displays[(job_id, name)] = definition
        return list(columns), [list(r) for r in rows]

    def _read_journal(self, source):
        entries = self._need(self._journal, 'journal entries')(int(source['days']), source.get('category') or None)
        rows = [[str(e.get('occurred_at') or ''), str(e.get('kind') or ''), str(e.get('outcome') or ''), str(e.get('summary') or ''), str(e.get('engine') or ''),
                 str(e.get('target') or ''), '' if e.get('duration_ms') is None else str(e['duration_ms'])] for e in entries]
        return ['When', 'Kind', 'Outcome', 'What happened', 'Engine', 'Target', 'Duration (ms)'], rows

    def _read_health(self, source):
        columns, rows = self._need(self._health, 'Health Reporter reports')(source['report'], int(source['days']))
        return list(columns), [list(r) for r in rows]

    def _read_incidents(self, source):
        columns, rows = self._need(self._incidents, 'incidents')(source['report'], days=source.get('days'), incident=source.get('incident'))
        return list(columns), [list(r) for r in rows]

    def _read_backup(self, source):
        columns, rows = self._need(self._backup, 'the backup record')(source['report'], int(source['days']))
        return list(columns), [list(r) for r in rows]

    def _read_connections(self, source):
        found = self._need(self._connections, 'connections')()
        rows = [[str(c.get('name') or ''), str(c.get('engine') or ''), str(c.get('verification_state') or 'unverified')] for c in found]
        return ['Connection', 'Engine', 'State'], sorted(rows, key=lambda r: r[0].casefold())

    def _read_principals(self, source):
        answer = self._need(self._principals, 'principals')(int(source['sid']))
        if answer.get('supported') is False:
            raise SourceUnavailable(answer.get('capabilities', {}).get('visibility_message') or 'this engine has no principals')
        capabilities = answer.get('capabilities') or {}
        if capabilities.get('visibility_state') == 'denied':
            raise NoAccess(capabilities.get('visibility_message') or 'the server does not let you read its principals')
        rows = []
        for kind, items in (('User', answer.get('users') or []), ('Role', answer.get('roles') or [])):
            for p in items:
                rows.append([str(p.get('name') or ''), str(p.get('host') or ''), kind, 'yes' if p.get('is_admin') else 'no', 'yes' if p.get('locked') else 'no',
                             ', '.join(sorted(str(m.get('role') or '') for m in (p.get('member_of') or []))), ', '.join(p.get('system_privileges') or [])])
        return ['Name', 'Host', 'Kind', 'Administrator', 'Locked', 'Roles held', 'System privileges'], sorted(rows, key=lambda r: (r[2] != 'User', r[0].casefold()))

    # -- the chart provider --------------------------------------------------------------------------------------------------------------------------------------
    def charts(self, block: Mapping, columns: list[str], rows: list[list[Any]]) -> bytes:
        ref = block['display']
        definition = self._displays.get((ref['job_id'], ref['display']))
        if definition is None:
            raise SourceUnavailable('the display was not read')
        return chart_module.chart_for_block(definition, columns, rows, block)


AVAILABILITY_COLUMNS = ['Object', 'Kind', 'Available (%)', 'Problem time (min)', 'Scheduled downtime (min)', 'Unknown time (min)']
ALERT_COLUMNS = ['When (UTC)', 'Object', 'Event', 'State', 'Detail']
TREND_COLUMNS = ['Day (UTC)', 'Object', 'Kind', 'Available (%)', 'Scheduled downtime (min)', 'Unknown time (min)']
MAX_TREND_DAYS = 90
INCIDENT_LIST_COLUMNS = ['Started (UTC)', 'Title', 'Severity', 'State', 'Cause', 'To acknowledge (min)', 'To mitigate (min)', 'To resolve (min)']
INCIDENT_TIMELINE_COLUMNS = ['When (UTC)', 'Source', 'What', 'State', 'Detail']
INCIDENT_CAUSE_COLUMNS = ['Cause', 'Incidents', 'Resolved', 'Mean time to resolve (min)', 'Longest to resolve (min)']
BACKUP_RECORD_COLUMNS = ['When (UTC)', 'Server', 'Database', 'Kind', 'Result', 'Recorded', 'Detail']
BACKUP_LATEST_COLUMNS = ['Server', 'Last backup (UTC)', 'Backup result', 'Last restore test (UTC)', 'Restore test result', 'Proof']


def health_adapter(open_store: Callable[[], Any], load: Callable[[Any], tuple], clock: Callable[[], float] | None = None):
    """Health Reporter availability and alert history as table rows: ``open_store()`` gives a store (closed after), ``load(store)`` its configuration.
    Time with no known state is its own column, never counted as up."""
    import time
    from pgadmin.cdeadmin.health_reporter import reports as hr

    def read(report: str, days: int):
        end = (clock or time.time)()
        start = end - days * 86400
        store = open_store()
        try:
            if report == 'availability':
                config = load(store)[0]
                rows = []
                for r in hr.availability(store, config, start, end):
                    good = sum(v for s, v in r['seconds'].items() if s in hr.GOOD)
                    rows.append([r['description'], r['kind'], '' if r['available'] is None else '%.3f' % r['available'], str(round((r['known'] - good) / 60)),
                                 str(round(r['downtime'] / 60)), str(round(r['undetermined'] / 60))])
                return AVAILABILITY_COLUMNS, rows
            if report == 'alerts':
                rows = [[datetime.datetime.fromtimestamp(i['at'], datetime.timezone.utc).strftime('%Y-%m-%d %H:%M:%S'), i['key'], i['kind'], i.get('state') or '', str(i.get('detail') or '')[:200]]
                        for i in hr.alerts(store, start, end)]
                return ALERT_COLUMNS, rows
            if report == 'trends':
                if days > MAX_TREND_DAYS:
                    raise SourceUnavailable('trends cover at most %d days' % MAX_TREND_DAYS)
                config = load(store)[0]
                rows = []
                for back in range(days, 0, -1):
                    day_end = end - (back - 1) * 86400
                    for r in hr.availability(store, config, day_end - 86400, day_end):
                        rows.append([datetime.datetime.fromtimestamp(day_end - 86400, datetime.timezone.utc).strftime('%Y-%m-%d'), r['description'], r['kind'],
                                     '' if r['available'] is None else '%.3f' % r['available'], str(round(r['downtime'] / 60)), str(round(r['undetermined'] / 60))])
                return TREND_COLUMNS, rows
            raise SourceUnavailable('this Health Reporter report is not available to reports')
        finally:
            store.close()
    return read


def journal_adapter(journal, user_id: int, clock: Callable[[], datetime.datetime] | None = None) -> Callable[[int, str | None], list[Mapping]]:
    """Entries of the person's own journal (never another's) from ``days`` ago, newest first, limited to a category (the first part of the kind) if given."""
    now = clock or (lambda: datetime.datetime.now(datetime.timezone.utc))

    def read(days: int, category: str | None) -> list[Mapping]:
        since = now() - datetime.timedelta(days=days)
        entries = journal.entries(user_id, since=since, limit=MAX_ROWS)
        return [e for e in entries if not category or str(e.get('kind', '')).split('.')[0] == category]
    return read


def display_adapter(read_job: Callable[[str], Mapping], read_rows: Callable) -> Callable[[str, str], tuple[Mapping, list[str], list[list[Any]]]]:
    """An Analytics display's rows through the display's own result policy, filters and aggregation. ``read_job(job_id)`` returns the job as the person may
    read it (raising ``NoAccess`` or ``SourceUnavailable``); ``read_rows`` is the Analytics reader for its datasources."""
    def read(job_id: str, name: str):
        from ..bi_jobs.runner import display_table
        job = read_job(job_id)
        display = next((d for d in job.get('displays', []) if d['name'] == name), None)
        if display is None:
            raise SourceUnavailable('the job has no display named %s' % name)
        try:
            table = display_table(read_rows, job, display, None)
        except (NoAccess, SourceUnavailable):
            raise
        except Exception as error:  # noqa: BLE001 - the reason is the class and message of Analytics' own refusal, never a value
            raise SourceUnavailable('Analytics could not read the display (%s)' % type(error).__name__) from None
        return display, table['columns'], table['rows']
    return read


def _minutes(seconds):
    return '' if seconds is None else str(round(seconds / 60))


def incidents_adapter(incidents, user_id: int, journal=None) -> Callable[..., tuple[list[str], list[list[Any]]]]:
    """The person's own incidents (PM-INC) as table rows. ``list`` has the response times worked out from the incident's own times (PM-SUP-05); ``causes`` counts by the
    cause chosen on the incident (PM-SUP-03); ``timeline`` is the incident's own entries and, when the person shared a window of their activity journal with it, those
    entries too (never statement text). An incident that is not the person's is not found."""
    from pgadmin.cdeadmin.work_store.store import WorkStoreNotFound

    def read(report: str, *, days=None, incident=None):
        if report == 'list':
            return INCIDENT_LIST_COLUMNS, [[i['started_at'], i['title'], i['severity'], i['state'], i['cause'] or 'not set', _minutes(i['durations']['to_acknowledge']),
                                            _minutes(i['durations']['to_mitigate']), _minutes(i['durations']['to_resolve'])] for i in incidents.list(user_id, days=days or 30)]
        if report == 'causes':
            groups: dict[str, list] = {}
            for i in incidents.list(user_id, days=days or 30):
                groups.setdefault(i['cause'] or 'not set', []).append(i)
            rows = []
            for cause, found in sorted(groups.items(), key=lambda kv: (-len(kv[1]), kv[0])):
                taken = [i['durations']['to_resolve'] for i in found if i['durations']['to_resolve'] is not None]
                rows.append([cause, str(len(found)), str(len(taken)), _minutes(sum(taken) / len(taken)) if taken else '', _minutes(max(taken)) if taken else ''])
            return INCIDENT_CAUSE_COLUMNS, rows
        if report == 'timeline':
            try:
                found = incidents.get(user_id, incident)
            except WorkStoreNotFound:
                raise SourceUnavailable('that incident was not found among your incidents') from None
            rows = [[e['at'], 'Incident record', {'state': 'State change', 'note': 'Note', 'link': 'Link'}.get(e['kind'], e['kind']), e['state'], e['text']] for e in found['timeline']]
            if journal is not None:
                try:
                    for e in journal.shared_entries('incident', found['id']):
                        rows.append([str(e.get('occurred_at') or ''), 'Activity journal', str(e.get('kind') or ''), str(e.get('outcome') or ''), str(e.get('summary') or '')])
                except Exception:  # noqa: BLE001 - the journal is optional; the incident's own entries stand alone
                    pass
            return INCIDENT_TIMELINE_COLUMNS, sorted(rows, key=lambda r: r[0])
        raise SourceUnavailable('this incident report is not available to reports')
    return read


def backup_adapter(records, user_id: int, servers: Callable[[], list[tuple[int, str]]] | None = None, clock: Callable[[], datetime.datetime] | None = None):
    """Backup proof (DM-OPS-06, PM-SYS): ``records`` is every backup, restore and restore test written down for the person; ``latest`` has one row for each of the person's
    servers and says **Not recorded** where nothing is written down, never "ok" (an unknown result stays unknown)."""
    now = clock or (lambda: datetime.datetime.now(datetime.timezone.utc))

    def names() -> dict[int, str]:
        return {int(i): str(n) for i, n in (servers() if servers else [])}

    def read(report: str, days: int):
        if report == 'records':
            since = (now() - datetime.timedelta(days=days)).strftime('%Y-%m-%dT%H:%M:%SZ')
            label = names()
            return BACKUP_RECORD_COLUMNS, [[r['happened_at'], label.get(r['server_id'], 'Server %d' % r['server_id']), r['database_name'], r['kind'].replace('_', ' '), r['result'],
                                            'by Studio' if r['source'] == 'robin' else 'made elsewhere, not verified', r['detail']]
                                           for r in records.list(user_id, limit=MAX_ROWS) if r['happened_at'] >= since]
        if report == 'latest':
            newest, label, rows = records.latest(user_id), names(), []
            for sid in sorted(set(label) | set(newest), key=lambda i: label.get(i, '').casefold()):
                proof = newest.get(sid, {})
                backup, test = proof.get('backup'), proof.get('restore_test')
                rows.append([label.get(sid, 'Server %d' % sid), backup['happened_at'] if backup else '', backup['result'] if backup else 'not recorded',
                             test['happened_at'] if test else '', test['result'] if test else 'not recorded',
                             'A backup and a restore test are recorded' if backup and test else ('A backup is recorded; it was never test restored' if backup else 'Not recorded')])
            return BACKUP_LATEST_COLUMNS, rows
        raise SourceUnavailable('this backup report is not available to reports')
    return read
