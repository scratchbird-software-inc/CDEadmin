##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Refresh of cached datasources when the remote server publishes an event (docs/ANALYTICS_JOB_MODEL.md section 5.1).

Firebird events (``POST_EVENT`` from server-side code) are the only kind today.  While ScratchBird Studio is open, one native
subscription per cached datasource listens for the event names of its ``event`` triggers, over the owner's own open connection;
a rise in an event's count refreshes the cache.  Counts are not durable history: a subscription that is lost (the connection
dropped, the lease ran out) may have missed events, so the watcher starts a new one and refreshes once to catch up.  A burst of
events refreshes once per ``debounce`` seconds, not once per event.  A headless listener under a service account is beta.
"""

from __future__ import annotations

import time
from typing import Callable, Iterable, Mapping

LISTENING = ('starting', 'listening')


def event_names(ds: Mapping) -> list[str]:
    """The distinct event names of a cached datasource's event triggers, in order (a subscription takes up to 15)."""
    if ds.get('mode') != 'cached':
        return []
    names: list[str] = []
    for trigger in (ds.get('cache') or {}).get('refresh', {}).get('triggers', []):
        if trigger.get('kind') == 'event' and trigger.get('event') and trigger['event'] not in names:
            names.append(trigger['event'])
    return names[:15]


class EventWatcher:
    """``jobs()`` yields ``(user_id, job)``; ``start(user_id, job, ds, names)`` returns a snapshot with ``subscription_id``;
    ``poll(user_id, job, ds, subscription_id)`` and ``stop(...)`` likewise; ``refresh(user_id, job, ds)`` refreshes the cache."""

    def __init__(self, jobs: Callable[[], Iterable], start: Callable, poll: Callable, stop: Callable, refresh: Callable, *,
                 debounce: float = 5.0, clock: Callable[[], float] = time.monotonic, on_error: Callable | None = None):
        self.jobs, self.start, self.poll, self.stop, self.refresh = jobs, start, poll, stop, refresh
        self.debounce, self.clock = debounce, clock
        self.on_error = on_error or (lambda *a: None)
        self.subs: dict[tuple[str, str], dict] = {}
        self.lost: set[tuple[str, str]] = set()
        self.pending: set[tuple[str, str]] = set()
        self.last_refresh: dict[tuple[str, str], float] = {}

    def _refresh(self, key, user_id, job, ds) -> bool:
        if self.clock() - self.last_refresh.get(key, float('-inf')) < self.debounce:
            self.pending.add(key)                       # too soon after the last one: do it on a later pass
            return False
        self.pending.discard(key)
        self.last_refresh[key] = self.clock()
        self.refresh(user_id, job, ds)
        return True

    def run_once(self) -> list[tuple[str, str]]:
        """One pass: keep a subscription per watched datasource, and refresh those whose events rose.  Returns the refreshed pairs."""
        wanted = {}
        for user_id, job in self.jobs():
            for ds in job.get('datasources', []):
                names = event_names(ds)
                if names:
                    wanted[(job['job_id'], ds['name'])] = (user_id, job, ds, names)
        for key in [k for k in self.subs if k not in wanted or self.subs[k]['names'] != wanted[k][3]]:
            sub = self.subs.pop(key)
            try:
                self.stop(sub['user_id'], sub['job'], sub['ds'], sub['id'])
            except Exception as error:
                self.on_error(key, error)
        self.pending &= set(wanted)
        done = []
        for key, (user_id, job, ds, names) in wanted.items():
            try:
                sub = self.subs.get(key)
                if sub is None:
                    snapshot = self.start(user_id, job, ds, names)
                    self.subs[key] = {'id': snapshot['subscription_id'], 'names': names, 'user_id': user_id, 'job': job, 'ds': ds,
                                      'counts': {n: int((snapshot.get('counts') or {}).get(n) or 0) for n in names}}
                    if key in self.lost:                   # events may have been missed while nothing listened
                        self.lost.discard(key)
                        if self._refresh(key, user_id, job, ds):
                            done.append(key)
                    continue
                sub['job'], sub['ds'] = job, ds
                snapshot = self.poll(user_id, job, ds, sub['id'])
                if snapshot.get('state') not in LISTENING:
                    self.subs.pop(key, None)               # failed, expired or stopped: start a new one on the next pass
                    self.lost.add(key)
                    self.on_error(key, RuntimeError(f'the event subscription ended ({snapshot.get("state")})'))
                    continue
                counts = {n: int((snapshot.get('counts') or {}).get(n) or 0) for n in names}
                rose = any(counts[n] > sub['counts'].get(n, 0) for n in names)
                sub['counts'] = counts
                if (rose or key in self.pending) and self._refresh(key, user_id, job, ds):
                    done.append(key)
            except Exception as error:                      # one datasource never stops the others
                self.subs.pop(key, None)
                self.lost.add(key)
                self.on_error(key, error)
        return done

    def close(self) -> None:
        for key, sub in list(self.subs.items()):
            try:
                self.stop(sub['user_id'], sub['job'], sub['ds'], sub['id'])
            except Exception as error:
                self.on_error(key, error)
        self.subs.clear()
