##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Refresh of cached datasources on their interval and schedule triggers (docs/ANALYTICS_JOB_MODEL.md section 5.1).

In the alpha a refresh runs only while ScratchBird Studio is open (owner decision, 2026-12-01): a small in-process runner wakes
up periodically, asks which cached datasources are due, and refreshes each over its owner's open connection.  A connection
that is not open is skipped quietly (the cache stays as it is and shows its age).  A headless refresh service under a
service account is a beta item.  Server events, Kafka and manual triggers are not timed: they refresh on their own cause.
"""

from __future__ import annotations

import datetime
import threading
from typing import Callable, Iterable, Mapping

TIMED = ('interval', 'schedule')


def _aware(moment: datetime.datetime) -> datetime.datetime:
    return moment if moment.tzinfo else moment.replace(tzinfo=datetime.timezone.utc)


def next_due(trigger: Mapping, last: datetime.datetime | None) -> datetime.datetime | None:
    """When a timed trigger next fires after ``last`` (UTC); ``None`` for a trigger that is not timed.  No refresh yet: due now."""
    kind = trigger.get('kind')
    if kind not in TIMED:
        return None
    if last is None:
        return datetime.datetime.min.replace(tzinfo=datetime.timezone.utc)
    last = _aware(last)
    if kind == 'interval':
        return last + datetime.timedelta(seconds=int(trigger['seconds']))
    import zoneinfo
    from croniter import croniter
    try:
        zone = zoneinfo.ZoneInfo(trigger.get('time_zone') or 'UTC')
    except zoneinfo.ZoneInfoNotFoundError:
        zone = zoneinfo.ZoneInfo('UTC')
    local_last = last.astimezone(zone)
    return croniter(trigger['cron'], local_last).get_next(datetime.datetime).astimezone(datetime.timezone.utc)


def is_due(ds: Mapping, status: Mapping, now: datetime.datetime) -> bool:
    """Whether a cached datasource should be refreshed now, given its cache status row."""
    if ds.get('mode') != 'cached':
        return False
    cache = ds['cache']
    now = _aware(now)
    if status.get('state') == 'refreshing':
        return False
    last = status.get('last_refresh_at')
    failures = int(status.get('failure_count') or 0)
    failure = cache.get('failure') or {}
    if failures and last is not None and failures <= int(failure.get('retries', 3)):
        # a failed refresh is retried after the back-off, until its retries are used up
        return now >= _aware(last) + datetime.timedelta(seconds=int(failure.get('backoff_seconds', 300)))
    last_ok = status.get('last_success_at')
    reference = last_ok if failures == 0 else last
    for trigger in cache['refresh']['triggers']:
        due = next_due(trigger, reference)
        if due is not None and now >= due:
            return True
    return False


class RefreshScheduler:
    """Wakes every ``tick`` seconds and refreshes what is due.

    ``jobs()`` yields ``(user_id, job)`` with the job's datasources; ``status(job_id, ds)`` returns the cache row;
    ``refresh(user_id, job, ds)`` performs the refresh and may raise (a connection that is not open, for example).
    """

    def __init__(self, jobs: Callable[[], Iterable], status: Callable, refresh: Callable, *, tick: float = 15.0,
                 clock: Callable[[], datetime.datetime] | None = None, on_error: Callable | None = None, also: Callable | None = None):
        self.jobs, self.status, self.refresh_one, self.tick = jobs, status, refresh, tick
        self.also = also                                  # another pass on each tick (the event watcher)
        self.clock = clock or (lambda: datetime.datetime.now(datetime.timezone.utc))
        self.on_error = on_error or (lambda *a: None)
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._busy: set[tuple[str, str]] = set()

    def run_once(self) -> list[tuple[str, str]]:
        """One pass: refresh every due cached datasource.  Returns the (job, datasource) pairs refreshed."""
        done = []
        now = self.clock()
        for user_id, job in self.jobs():
            for ds in job.get('datasources', []):
                key = (job['job_id'], ds['name'])
                if ds.get('mode') != 'cached' or key in self._busy:
                    continue
                try:
                    if not is_due(ds, self.status(job['job_id'], ds), now):
                        continue
                    self._busy.add(key)
                    try:
                        self.refresh_one(user_id, job, ds)
                        done.append(key)
                    finally:
                        self._busy.discard(key)
                except Exception as error:                  # one datasource never stops the others
                    self.on_error(key, error)
        return done

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._stop.clear()

        def loop():
            while not self._stop.wait(self.tick):
                try:
                    self.run_once()
                except Exception as error:
                    self.on_error(('scheduler', ''), error)
                if self.also is not None:
                    try:
                        self.also()
                    except Exception as error:
                        self.on_error(('events', ''), error)
        self._thread = threading.Thread(target=loop, name='bi-job-refresh', daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        close = getattr(self.also, '__self__', None)
        if close is not None and hasattr(close, 'close'):
            close.close()
