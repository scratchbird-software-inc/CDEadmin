##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""The check scheduler (HR-NAG-CHK-01, 11): what is due, run on a bounded pool, put through the state engine and stored.

Nothing runs while command execution is off (HR-D9): objects stay "not yet checked", with that said as their note. The clock is passed in.
Not built here: notifications, passive results, downtime, event handlers, retention of the schedule over a restart (checks are spread again).
"""

from __future__ import annotations

import time
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from dataclasses import replace

from . import model, notify, status_views, state as states

CACHED_HOST_HORIZON = 15.0


class Engine:
    def __init__(self, config: model.Configuration, store, runner, *, resources=None, clock=time.time, workers: int = 16, delivery=None):
        self.config, self.store, self.runner = config, store, runner
        self.delivery = delivery                        # delivery.TrayDelivery, or None: decisions are logged and nothing is delivered
        self.resources = dict(resources or {})
        self._secrets = [value for name, value in self.resources.items() if name != 'USER1']
        self.clock = clock
        self.workers = max(1, int(workers))
        self.pool = ThreadPoolExecutor(max_workers=self.workers, thread_name_prefix='health-check')
        self.running: dict = {}                         # future -> key
        saved = store.states()
        self.states = {key: saved.get(key) or states.CheckState() for key in config.checks}
        self.next_check: dict = {}
        self.switches: dict = {}
        self._schedule()

    def _schedule(self):
        now = self.clock()
        active = [check for check in self.config.checks.values() if check.active]
        off = []
        for index, check in enumerate(sorted(active, key=lambda c: (c.kind != 'host', c.key))):
            # Hosts first, then services, spread so that everything does not start at once.
            self.next_check[check.key] = now + min(check.interval, self.config.spread) * index / max(1, len(active))
        for check in self.config.checks.values():
            self.next_check.setdefault(check.key, now)
            current = self.states[check.key]
            if not check.active and current.note != 'checks off':
                self.states[check.key] = states.checks_off(current, now, check.kind)
                off.append({'key': check.key, 'state': self.states[check.key], 'now': now})
            elif check.active and not self.runner.enabled and current.state is None:
                self.states[check.key] = replace(current, note='command execution is off')
        if off:
            self.store.record(off)

    def close(self):
        self.pool.shutdown(wait=True, cancel_futures=True)

    # -- one step ---------------------------------------------------------------------------------------------------------------

    def host_state(self, host):
        found = self.states.get('host:%s' % host)
        return found.state if found else None

    def on(self, check, name):
        """Is this feature on for this object? Off everywhere beats an object's own choice; an object's choice beats its configuration (HR-D30)."""
        if self.switches.get('*', {}).get(name) is False:
            return False
        mine = self.switches.get(check.key, {}).get(name)
        if mine is not None:
            return mine
        return {'active_checks': check.active, 'notifications': check.notify_on, 'flap_detection': check.flap_detection, 'passive_checks': True, 'event_handlers': check.handler_on}[name]

    def _held_by(self, check):
        """The dependency that holds this check back, or None (HR-D19: the object keeps its last state)."""
        for master, letters in self.config.dependencies.get(check.key, ()):
            current = self.states.get(master)
            if current and any(current.state in model.STATE_LETTERS.get(letter, ()) for letter in letters):
                return master
        return None

    def _command(self, check):
        found = self.config.commands.get(check.command)
        if found is None:
            return None, 'The check command "%s" is not defined.' % check.command if check.command else 'No check command is set.'
        return found, None

    def tick(self) -> int:
        """Start what is due and take in what has finished. Returns the number of results taken in."""
        now = self.clock()
        try:
            self.switches = self.store.switches()
        except Exception:  # noqa: BLE001 - keep the last known switches
            pass
        records = self._harvest(done=[future for future in self.running if future.done()], now=now)
        records.extend(self._passive(now))
        self._flexible(now)
        for key in self.store.take_check_requests():            # "check now" from the screens (HR-NAG-CTL-04)
            if key in self.next_check:
                self.next_check[key] = now
        for key, check in self.config.checks.items():              # HR-D21: off is UNKNOWN "checks off", never OK; shown even when nothing can run
            if not self.on(check, 'active_checks') and self.states[key].note != 'checks off':
                self.states[key] = states.checks_off(self.states[key], now, check.kind)
                records.append({'key': key, 'state': self.states[key], 'now': now})
        if self.runner.enabled:
            busy = set(self.running.values())
            due = sorted((when, key) for key, when in self.next_check.items() if when <= now and key not in busy and self.on(self.config.checks[key], 'active_checks'))
            for _when, key in due:
                if len(self.running) >= self.workers * 2:
                    break
                check = self.config.checks[key]
                if not model.in_period(self.config.periods, check.period, now):
                    later = model.next_in_period(self.config.periods, check.period, now)
                    self.next_check[key] = later if later is not None else now + 86400
                    continue
                master = self._held_by(check)
                if master:
                    note = 'held back: depends on %s' % master
                    if self.states[key].note != note:
                        self.states[key] = replace(self.states[key], note=note)
                        records.append({'key': key, 'state': self.states[key], 'now': now,
                                        'events': [states.Event('dependency', note)]})
                    self.next_check[key] = now + check.interval
                    continue
                self.running[self.pool.submit(self._run, check)] = key
        if records:
            self.store.record(records)
            self._notify(records, now)
            self._handlers(records, now)
        return sum(1 for record in records if 'result' in record)

    def _passive(self, now):
        """Results sent in from outside (HR-NAG-CTL-04). Nothing is run: a passive result is taken as the answer, so it works with command execution off. A result for an
        object whose passive checks are switched off, or that is not in the configuration, is dropped."""
        from .runner import Outcome
        try:
            waiting = self.store.take_passive()
        except Exception:  # noqa: BLE001 - leave them for the next step
            return []
        records = []
        for key, state_name, output, source, _at in waiting:
            check = self.config.checks.get(key)
            if check is None or not self.on(check, 'passive_checks'):
                continue
            record = self._apply(check, Outcome(state_name, '%s (passive, from %s)' % (output or state_name, source)), None, now)
            self.next_check[key] = max(self.next_check.get(key, now), now + check.interval) if not check.active else self.next_check.get(key, now)
            records.append(record)
        return records

    def _flexible(self, now):
        """A flexible downtime waits inside its window and starts when the object is first in a problem, lasting its duration from then (HR-NAG-CTL-01)."""
        try:
            waiting = self.store.flexible_downtimes()
        except Exception:  # noqa: BLE001
            return
        for item in waiting:
            if item['end'] <= now:
                continue
            current = self.states.get(item['key'])
            if item['start'] <= now < item['end'] and current is not None and current.state not in (None, 'UP', 'OK') and current.state != 'PENDING' and current.note != 'checks off':
                try:
                    self.store.start_flexible(item['id'], now)
                except Exception:  # noqa: BLE001
                    return

    def _handlers(self, records, now):
        """Run each object's event handler on a state change, soft or hard (HR-NAG-CTL-04). It is a command, so it runs only when command execution is on (HR-D9), only for
        a defined command, and its result is logged as an event; a handler's failure never stops checking."""
        if not self.runner.enabled:
            return
        for item in records:
            check = self.config.checks.get(item['key'])
            kinds = {event.kind for event in item.get('events') or ()}
            if check is None or not check.handler or not (kinds & {'soft', 'hard', 'recovery', 'soft-recovery'}) or not self.on(check, 'event_handlers'):
                continue
            command = self.config.commands.get(check.handler)
            if command is None:
                continue
            try:
                host = self.config.checks.get('host:%s' % check.host)
                found = model.macros(check, item['state'], host, self.host_state(check.host), self.resources)
                outcome = self.runner.run(command, found, timeout=check.timeout, secrets=self._secrets) if isinstance(command, str) else self.runner.run(command[0], found, timeout=check.timeout, secrets=self._secrets)
                self.store.record([{'key': check.key, 'state': self.states[check.key], 'now': now,
                                    'events': [states.Event('handler', 'event handler %s: %s' % (check.handler, (outcome.output or outcome.state)[:300]))]}])
            except Exception:  # noqa: BLE001
                continue

    def _notify(self, records, now):
        """Decide who would be told about these results and log it. Nothing is sent (notify.py)."""
        try:
            last = self.store.last_notifications()
            acks = self.store.acknowledgements()
            downs = self.store.downtimes(now)
        except Exception:  # noqa: BLE001 - deciding is never allowed to stop checking
            return
        parents = {c.host: c.parents for c in self.config.checks.values() if c.kind == 'host'}
        logged = []
        for item in records:
            check = self.config.checks.get(item['key'])
            if check is None or 'result' not in item:
                continue
            host = self.states.get('host:%s' % check.host) if check.kind == 'service' else None
            decisions = notify.decide(self.config, replace(check, notify_on=self.on(check, 'notifications')), item['state'], item.get('events') or (), now, last.get(check.key),
                                      host.state if host else None, bool(acks.get(check.key) and (acks[check.key]['sticky'] or acks[check.key]['state'] == item['state'].state)), status_views.in_downtime(None, downs, check.key, check.host, parents),
                                      number=self.store.notice_number(check.key) if check.key in self.config.escalations else 0)
            if decisions:
                if self.delivery is not None:
                    self.delivery.deliver(check, item['state'], decisions)
                logged.append((check.key, now, item['state'].state, decisions, notify.DELIVERY))
        if logged:
            try:
                self.store.log_notifications(logged)
            except Exception:  # noqa: BLE001 - a notice that cannot be logged must not stop checking
                return

    def drain(self, timeout: float = 120.0) -> int:
        """Wait for everything running and take it in."""
        taken, deadline = 0, time.monotonic() + timeout
        while self.running and time.monotonic() < deadline:
            done, _ = wait(list(self.running), timeout=max(0.0, deadline - time.monotonic()), return_when=FIRST_COMPLETED)
            records = self._harvest(done=list(done), now=self.clock())
            if records:
                self.store.record(records)
            taken += len(records)
        return taken

    def _run(self, check):
        command, problem = self._command(check)
        if command is None:
            from .runner import Outcome
            return Outcome('UNKNOWN', problem), None
        host = self.config.checks.get('host:%s' % check.host)
        found = model.macros(check, self.states[check.key], host, self.host_state(check.host), self.resources)
        outcome = self.runner.run(command[0], found, timeout=check.timeout, secrets=self._secrets)
        return outcome, (check.command, command[1])

    def _harvest(self, done, now):
        records = []
        # Host results first, so reachability and "host is down" see the newest answer.
        for future in sorted(done, key=lambda f: (not self.running[f].startswith('host:'), self.running[f])):
            key = self.running.pop(future)
            check = self.config.checks[key]
            try:
                outcome, run = future.result()
            except Exception:  # noqa: BLE001 - a fault in one check is that check's UNKNOWN
                from .runner import Outcome
                outcome, run = Outcome('UNKNOWN', 'The check could not be run.'), None
            records.append(self._apply(check, outcome, run, now))
        return records

    def _apply(self, check, outcome, run, now):
        previous = self.states[check.key]
        result, force_hard = outcome.state, False
        if check.kind == 'host':
            parents = [self.host_state(parent) for parent in check.parents]
            result = states.reachability(states.host_state(result), parents)
        elif result != 'OK':
            host = self.states.get('host:%s' % check.host)
            if host and host.state not in (None, 'UP'):
                force_hard = True
            elif host and (host.last_check is None or now - host.last_check > CACHED_HOST_HORIZON):
                self.next_check['host:%s' % check.host] = now           # ask the host now: it may be the cause
        new, events = states.apply_result(previous, result, now, max_attempts=check.max_attempts, output=outcome.output,
                                          force_hard=force_hard, flap_detection=self.on(check, 'flap_detection'), low_flap=check.low_flap,
                                          high_flap=check.high_flap)
        self.states[check.key] = new
        soft_problem = new.state_type == 'SOFT' and new.state not in states.GOOD
        self.next_check[check.key] = now + (check.retry if soft_problem else check.interval)
        return {'key': check.key, 'state': new, 'events': events, 'result': outcome, 'run': run, 'now': now}
