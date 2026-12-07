##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""The Analytics Monitor (docs/ANALYTICS_MODULE.md AN-MON-01, AN-LIB-20; donor decision D11): the usage and health of Analytics itself.

It answers for one person, over what that person may see: which cached datasources refreshed and how it ended, what is queued to run,
which deliveries failed, how many dashboard-server devices were seen lately, and how much of the trash and result allowances is used.
It **only reads**: it never creates a cache row, switches a delivery or refreshes anything (the screen calls the existing routes for
Retry, Pause and Resume, so the same permission checks apply). Infrastructure monitoring is Health Reporter's, not this.

The collaborators are handed in as functions so the rules here are tested without a server (``tools/tests/test_bi_job_monitor.py``).
"""

from __future__ import annotations

import datetime
from typing import Any, Callable, Mapping

from .scheduler import TIMED, next_due

WINDOWS = {'24h': datetime.timedelta(hours=24), '7d': datetime.timedelta(days=7)}
RECENT_DEVICE = datetime.timedelta(minutes=10)
DEFAULT_RESULT_BYTES = 256 * 1024 * 1024
MAX_ROWS = 200
_BAD = ('failed', 'stale')


def _aware(moment: Any) -> datetime.datetime | None:
    if isinstance(moment, str):
        try:
            moment = datetime.datetime.fromisoformat(moment.replace('Z', '+00:00'))
        except ValueError:
            return None
    if not isinstance(moment, datetime.datetime):
        return None
    return moment if moment.tzinfo else moment.replace(tzinfo=datetime.timezone.utc)


def _iso(moment: Any) -> str | None:
    value = _aware(moment)
    return value.isoformat() if value else None


def trigger_text(triggers: list[Mapping]) -> str:
    """A refresh trigger in words: ``every 15 min``, the cron text, or the name of an event or a manual refresh."""
    parts = []
    for trigger in triggers or []:
        kind = trigger.get('kind')
        if kind == 'interval':
            seconds = int(trigger.get('seconds') or 0)
            parts.append('every %d min' % (seconds // 60) if seconds >= 60 and seconds % 60 == 0 else 'every %d s' % seconds)
        elif kind == 'schedule':
            parts.append(str(trigger.get('cron') or 'schedule'))
        elif kind == 'server_event':
            parts.append('server event')
        elif kind == 'kafka':
            parts.append('Kafka')
        else:
            parts.append('manual')
    return ', '.join(parts) or 'manual'


class AnalyticsMonitor:
    def __init__(self, *, jobs: Callable[[int], list[dict]], peek: Callable[[str, Mapping], dict | None],
                 log: Callable[[str, int], list[dict]], deliveries: Callable[[int, str], list[dict]],
                 history: Callable[[int, str, int], list[dict]], publications: Callable[[int, str], list[dict]],
                 trash: Callable[[int], tuple[int, int]], result_limit: int = DEFAULT_RESULT_BYTES,
                 clock: Callable[[], datetime.datetime] | None = None):
        self.jobs, self.peek, self.log = jobs, peek, log
        self.deliveries, self.history, self.publications, self.trash = deliveries, history, publications, trash
        self.result_limit = int(result_limit)
        self.clock = clock or (lambda: datetime.datetime.now(datetime.timezone.utc))

    def overview(self, user_id: int, window: str = '24h') -> dict[str, Any]:
        span = WINDOWS.get(window)
        if span is None:
            raise ValueError('The window is one of: %s.' % ', '.join(WINDOWS))
        now = self.clock()
        since = now - span
        refresh_rows, queue, failures = [], [], []
        refreshes = failed = delivered = 0
        devices_total = devices_online = 0
        result_used = 0

        for job in self.jobs(user_id):
            job_id, name = job['job_id'], job.get('name') or job['job_id']
            for ds in job.get('datasources', []):
                if ds.get('mode') != 'cached':
                    continue
                row = self.peek(job_id, ds)
                cache = ds.get('cache') or {}
                triggers = (cache.get('refresh') or {}).get('triggers') or []
                entry = {'job_id': job_id.split('~')[0], 'job': name, 'datasource': ds['name'], 'trigger': trigger_text(triggers),
                         'last_refresh_at': None, 'state': 'never refreshed', 'rows': None, 'failure_count': 0, 'error': None, 'next_due_at': None}
                if row is not None:
                    entry.update(last_refresh_at=_iso(row.get('last_refresh_at')), state=row.get('state') or 'empty', rows=row.get('num_rows'),
                                 failure_count=int(row.get('failure_count') or 0), error=(row.get('last_error') or None) and str(row['last_error'])[:200])
                    if job.get('is_owner', True):
                        result_used += int(row.get('num_bytes') or 0)
                    for item in self.log(row['cache_id'], MAX_ROWS):
                        when = _aware(item.get('started_at'))
                        if when is not None and when >= since:
                            refreshes += 1
                            failed += 1 if item.get('outcome') in _BAD else 0
                timed = [t for t in triggers if t.get('kind') in TIMED]
                if timed:
                    last = _aware((row or {}).get('last_success_at'))
                    due = [next_due(t, last) for t in timed]
                    soonest = min((d for d in due if d is not None), default=None)
                    entry['next_due_at'] = _iso(soonest)
                    queue.append({'kind': 'refresh', 'job': name, 'item': ds['name'], 'job_id': entry['job_id'], 'next_at': entry['next_due_at'],
                                  'state': entry['state']})
                refresh_rows.append(entry)

            for delivery in self.deliveries(user_id, job_id):
                if delivery.get('next_run_at') and delivery.get('switch', {}).get('state') == 'on' and delivery.get('status') == 'active':
                    queue.append({'kind': 'delivery', 'job': name, 'item': delivery['name'], 'job_id': delivery['job_id'], 'delivery_id': delivery['id'],
                                  'next_at': delivery['next_run_at'], 'state': delivery.get('status')})
                for event in self.history(user_id, delivery['id'], 50):
                    when = _aware(event.get('at'))
                    if when is None or when < since:
                        continue
                    sent = event.get('deliveries') or []
                    delivered += sum(1 for d in sent if d.get('state') == 'delivered')
                    bad = [d for d in sent if d.get('state') in ('failed', 'outcome_unknown')]
                    if event.get('error_class') or bad:
                        failures.append({'at': _iso(when), 'job': name, 'item': delivery['name'], 'delivery_id': delivery['id'],
                                         'channel': (bad[0].get('channel') if bad else delivery.get('kind')),
                                         'reason': (event.get('error_message') or event.get('error_class')
                                                    or (bad[0].get('code') if bad else None) or event.get('outcome'))})
                if delivery.get('status') == 'paused' and delivery.get('pause_reason'):
                    queue.append({'kind': 'delivery', 'job': name, 'item': delivery['name'], 'job_id': delivery['job_id'], 'delivery_id': delivery['id'],
                                  'next_at': None, 'state': 'paused: %s' % delivery['pause_reason']})

            for publication in self.publications(user_id, job_id):
                for device in publication.get('fleet') or []:
                    if device.get('state') == 'active':
                        devices_total += 1
                        seen = _aware(device.get('last_seen_at'))
                        devices_online += 1 if seen is not None and now - seen <= RECENT_DEVICE else 0

        refresh_rows.sort(key=lambda r: (r['state'] not in ('failed', 'stale'), r['job'].casefold(), r['datasource'].casefold()))
        queue.sort(key=lambda q: (q['next_at'] is None, q['next_at'] or ''))
        failures.sort(key=lambda f: f['at'] or '', reverse=True)
        trash_used, trash_limit = self.trash(user_id)
        return {
            'window': window, 'as_of': _iso(now),
            'counts': {'refreshes': refreshes, 'failed': failed, 'deliveries': delivered, 'devices_online': devices_online,
                       'devices_total': devices_total, 'stale': sum(1 for r in refresh_rows if r['state'] in _BAD)},
            'refresh': refresh_rows[:MAX_ROWS], 'queue': queue[:MAX_ROWS], 'failures': failures[:MAX_ROWS],
            'allowance': {'trash': {'used': int(trash_used), 'limit': int(trash_limit)},
                          'results': {'used': int(result_used), 'limit': self.result_limit, 'enforced': False}},
        }
