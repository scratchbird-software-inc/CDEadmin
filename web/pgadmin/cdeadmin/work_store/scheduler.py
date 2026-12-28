##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""The Project Manager's scheduler (owner direction 2026-12-28; PM-SCH-03).

A schedule runs one **job** for its owner every N minutes (15 minutes to 31 days), as that person and with their access. The jobs are the Project Manager's own chores that
until now ran only when someone clicked:

``tracker_refresh``    read the person's linked issues again (``TrackerLinks.refresh_all``); one that cannot be read keeps its snapshot and says why
``version_reminders``  remind of databases whose engine version is unsupported or about to be (``SystemChecks.post_reminders``)
``asset_reminders``   put expired and due-soon assets into the person's attention feed and clear those no longer due (``AssetRegistry.post_reminders``)
``asset_checks``      check the connection of every linked asset, or one (``target`` = asset id), and keep the answer (``AssetStates.check``)
``people_sync``       read a people source (``target`` = source id), plan it and apply it (``People`` + the host's reader), so the directory follows an HR table

* **One run at a time.** ``run_due`` takes the schedules whose time has come, in order of when they were due; a schedule that is running (in this process) is skipped.
* **A missed schedule** (the application was closed, or a run took longer than the interval) runs **once**, marked ``late``, and the next time is counted from *now*, never
  replayed once per missed time.
* **A failing job** keeps its error (500 characters, never a stack, never a credential) and tries again at its next time; it is not switched off. Three schedules of one
  person failing never stop the rest.
* **It does nothing on its own** unless the host starts the loop (``start``, switched on by ``CDEADMIN_WORK_SCHEDULER``); tests call ``run_due`` with a clock.
* Nothing here sends anything outward. ``people_sync`` applies to the local directory only; the person who schedules it has chosen that. Reading a database source or checking a
  connection while nobody is signed in needs the connection to open without them (it saves its credentials); when it cannot, the run fails and says so.
"""

from __future__ import annotations

import threading
from datetime import datetime, timedelta, timezone
from typing import Any, Callable, Mapping

from pgadmin.cdeadmin.design_store.identifiers import uuid7

from .store import WorkStore, WorkStoreError, WorkStoreNotFound

JOBS = ('asset_reminders', 'asset_checks', 'people_sync', 'version_reminders', 'tracker_refresh')
MIN_MINUTES, MAX_MINUTES = 15, 31 * 24 * 60
MAX_SCHEDULES = 100
_TIME = '%Y-%m-%dT%H:%M:%SZ'
_COLUMNS = ('id', 'owner_id', 'job', 'target', 'every_minutes', 'enabled', 'next_run_at', 'last_run_at', 'last_ok', 'last_result', 'late', 'created_at', 'version')


def _now() -> str:
    return datetime.now(timezone.utc).strftime(_TIME)


def _plus(stamp: str, minutes: int) -> str:
    return (datetime.strptime(stamp, _TIME) + timedelta(minutes=minutes)).strftime(_TIME)


def _view(row: Mapping) -> dict[str, Any]:
    out = dict(row)
    for key in ('enabled', 'last_ok', 'late'):
        out[key] = bool(out[key])
    return out


class Schedules:
    def __init__(self, store: WorkStore | None = None, jobs: Mapping[str, Callable[[int, str], str]] | None = None, clock: Callable[[], str] | None = None):
        """``jobs`` maps a job name to ``run(user_id, target) -> a short result``. A job that raises has failed."""
        self.store = store or WorkStore()
        self.jobs = dict(jobs or {})
        self._clock = clock or _now
        self._running: set[str] = set()
        self._lock = threading.Lock()
        self._thread: threading.Thread | None = None
        self._stop = threading.Event()

    # -- keeping schedules ------------------------------------------------------------------------------------------
    def add(self, user_id, job, every_minutes, *, target='', first_run_at=None) -> dict[str, Any]:
        if job not in JOBS:
            raise WorkStoreError('A job is one of: %s.' % ', '.join(JOBS))
        try:
            minutes = int(every_minutes)
        except (TypeError, ValueError):
            raise WorkStoreError('Say how often, in minutes.') from None
        if not MIN_MINUTES <= minutes <= MAX_MINUTES:
            raise WorkStoreError('How often is %d minutes to %d minutes (31 days).' % (MIN_MINUTES, MAX_MINUTES))
        target = str(target or '').strip()[:200]
        if job == 'people_sync' and not target:
            raise WorkStoreError('Choose the people source to read.')
        now = self._clock()
        row = {'id': str(uuid7()), 'owner_id': int(user_id), 'job': job, 'target': target, 'every_minutes': minutes, 'enabled': 1, 'next_run_at': first_run_at or _plus(now, minutes),
               'last_run_at': '', 'last_ok': 1, 'last_result': '', 'late': 0, 'created_at': now, 'version': 1}

        def write(conn):
            if conn.execute('SELECT COUNT(*) FROM pm_schedule WHERE owner_id = ?', (int(user_id),)).fetchone()[0] >= MAX_SCHEDULES:
                raise WorkStoreError('A person may keep at most %d schedules.' % MAX_SCHEDULES)
            if conn.execute('SELECT 1 FROM pm_schedule WHERE owner_id = ? AND job = ? AND target = ?', (int(user_id), job, target)).fetchone():
                raise WorkStoreError('That job is already scheduled; change its schedule instead.')
            conn.execute(f'INSERT INTO pm_schedule ({", ".join(_COLUMNS)}) VALUES ({", ".join("?" * len(_COLUMNS))})', tuple(row[k] for k in _COLUMNS))
        self.store.run(write, write=True)
        return _view(row)

    def _get(self, conn, user_id, schedule_id) -> dict[str, Any]:
        found = conn.execute(f'SELECT {", ".join(_COLUMNS)} FROM pm_schedule WHERE id = ? AND owner_id = ?', (str(schedule_id), int(user_id))).fetchone()
        if found is None:
            raise WorkStoreNotFound('That schedule was not found.')
        return dict(zip(_COLUMNS, found))

    def update(self, user_id, schedule_id, *, every_minutes=None, enabled=None) -> dict[str, Any]:
        def write(conn):
            row = self._get(conn, user_id, schedule_id)
            sets = {}
            if every_minutes is not None:
                try:
                    minutes = int(every_minutes)
                except (TypeError, ValueError):
                    raise WorkStoreError('Say how often, in minutes.') from None
                if not MIN_MINUTES <= minutes <= MAX_MINUTES:
                    raise WorkStoreError('How often is %d minutes to %d minutes (31 days).' % (MIN_MINUTES, MAX_MINUTES))
                sets['every_minutes'] = minutes
                sets['next_run_at'] = _plus(self._clock(), minutes)
            if enabled is not None:
                sets['enabled'] = 1 if enabled else 0
                if enabled and not row['enabled']:
                    sets['next_run_at'] = _plus(self._clock(), sets.get('every_minutes', row['every_minutes']))      # switched on: from now, not for the time it was off
            if sets:
                sets['version'] = row['version'] + 1
                conn.execute('UPDATE pm_schedule SET %s WHERE id = ?' % ', '.join('%s = ?' % k for k in sets), (*sets.values(), row['id']))
            return {**row, **sets}
        return _view(self.store.run(write, write=True))

    def remove(self, user_id, schedule_id) -> dict[str, Any]:
        def write(conn):
            self._get(conn, user_id, schedule_id)
            conn.execute('DELETE FROM pm_schedule WHERE id = ?', (str(schedule_id),))
        self.store.run(write, write=True)
        return {'removed': str(schedule_id)}

    def list(self, user_id) -> list[dict[str, Any]]:
        rows = self.store.run(lambda c: c.execute(f'SELECT {", ".join(_COLUMNS)} FROM pm_schedule WHERE owner_id = ? ORDER BY job, target', (int(user_id),)).fetchall())
        return [_view(dict(zip(_COLUMNS, r))) for r in rows]

    # -- running ----------------------------------------------------------------------------------------------------
    def run_now(self, user_id, schedule_id) -> dict[str, Any]:
        """Run one schedule now, whatever its time, and keep the answer. Its next time is counted from now."""
        row = self.store.run(lambda c: self._get(c, user_id, schedule_id))
        return self._run(row, late=False)

    def run_due(self, at: str | None = None) -> list[dict[str, Any]]:
        """Run every enabled schedule whose time has come (of every person). Returns what ran."""
        now = at or self._clock()
        due = self.store.run(lambda c: c.execute(
            f'SELECT {", ".join(_COLUMNS)} FROM pm_schedule WHERE enabled = 1 AND next_run_at <= ? ORDER BY next_run_at, id', (now,)).fetchall())
        out = []
        for raw in due:
            row = dict(zip(_COLUMNS, raw))
            late = (datetime.strptime(now, _TIME) - datetime.strptime(row['next_run_at'], _TIME)) > timedelta(minutes=row['every_minutes'])
            out.append(self._run(row, late=late, now=now))
        return [r for r in out if r is not None]

    def _run(self, row, *, late, now=None) -> dict[str, Any] | None:
        with self._lock:
            if row['id'] in self._running:
                return None
            self._running.add(row['id'])
        stamp = now or self._clock()
        ok, result = True, ''
        try:
            job = self.jobs.get(row['job'])
            if job is None:
                raise WorkStoreError('The Project Manager cannot run %s here.' % row['job'])
            result = str(job(int(row['owner_id']), row['target']) or '')
        except WorkStoreError as error:
            ok, result = False, str(error)
        except Exception as error:  # noqa: BLE001 - a failing job keeps its kind of failure, never its detail
            ok, result = False, 'The job failed: %s' % type(error).__name__
        finally:
            with self._lock:
                self._running.discard(row['id'])
        result = result[:500]
        nxt = _plus(stamp, row['every_minutes'])
        self.store.run(lambda c: c.execute('UPDATE pm_schedule SET last_run_at = ?, last_ok = ?, last_result = ?, late = ?, next_run_at = ?, version = version + 1 WHERE id = ?',
                                          (stamp, 1 if ok else 0, result, 1 if late else 0, nxt, row['id'])), write=True)
        return {'id': row['id'], 'owner_id': row['owner_id'], 'job': row['job'], 'target': row['target'], 'ok': ok, 'result': result, 'late': late, 'ran_at': stamp, 'next_run_at': nxt}

    # -- the loop (the host starts it) ------------------------------------------------------------------------------
    def start(self, every_seconds: int = 60) -> None:
        if self._thread is not None and self._thread.is_alive():
            return

        def loop():
            while not self._stop.wait(every_seconds):
                try:
                    self.run_due()
                except Exception:  # noqa: BLE001 - the loop outlives any one failure
                    pass
        self._stop.clear()
        self._thread = threading.Thread(target=loop, name='pm-schedules', daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
