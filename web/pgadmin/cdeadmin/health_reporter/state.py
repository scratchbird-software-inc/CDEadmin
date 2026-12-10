##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Host and service states as pure functions (HR-NAG-CHK-04, 05, 08; HR-D20, HR-D21).

Soft and hard states, attempts, reachability through parents, flapping and staleness. Nothing here reads a clock, a file or a network.

The rules follow the publicly documented behaviour of Nagios Core, written from scratch. They are checked against this project's own
expectations only: no comparison with a running Nagios Core has been made (acceptance 12.2 is open).
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field, replace
from typing import List, Optional, Sequence

SERVICE_STATES = ('OK', 'WARNING', 'CRITICAL', 'UNKNOWN')
HOST_STATES = ('UP', 'DOWN', 'UNREACHABLE')
GOOD = ('OK', 'UP')
FLAP_WINDOW = 21


@dataclass(frozen=True)
class CheckState:
    state: Optional[str] = None            # None: not yet checked
    state_type: str = 'HARD'
    attempt: int = 1
    last_hard_state: Optional[str] = None
    history: tuple = ()
    flapping: bool = False
    flap_percent: float = 0.0
    last_check: Optional[float] = None
    last_change: Optional[float] = None
    output: str = ''
    note: str = ''                         # why the state is what it is, when not from a plugin ("checks off", "stale")

    def as_dict(self):
        data = asdict(self)
        data['history'] = list(self.history)
        return data

    @classmethod
    def from_dict(cls, data):
        known = {key: data[key] for key in cls.__dataclass_fields__ if key in data}
        known['history'] = tuple(known.get('history') or ())
        return cls(**known)


@dataclass(frozen=True)
class Event:
    kind: str                              # soft, hard, soft-recovery, recovery, flapping-start, flapping-stop
    detail: str = ''


def host_state(exit_state: str) -> str:
    """A host check's result: OK and WARNING mean the host answered; anything else does not."""
    return 'UP' if exit_state in ('OK', 'WARNING') else 'DOWN'


def reachability(state: str, parent_states: Sequence[Optional[str]]) -> str:
    """A host that is down is UNREACHABLE when it has parents and none of them is up. A parent not yet checked counts as up."""
    if state != 'DOWN' or not parent_states or any(parent in (None, 'UP') for parent in parent_states):
        return state
    return 'UNREACHABLE'


def flap_percent(history: Sequence[str]) -> float:
    """The share of state changes over the last 21 results, newer changes weighing more (0.8 for the oldest to 1.2 for the newest)."""
    window = list(history[-FLAP_WINDOW:])
    if not window:
        return 0.0
    window = [window[0]] * (FLAP_WINDOW - len(window)) + window
    steps = FLAP_WINDOW - 1
    total = sum(0.8 + 0.4 * index / (steps - 1) for index in range(steps) if window[index] != window[index + 1])
    return round(100.0 * total / steps, 2)


def apply_result(previous: CheckState, result: str, now: float, *, max_attempts: int, output: str = '', force_hard: bool = False,
                 flap_detection: bool = True, low_flap: float = 20.0, high_flap: float = 30.0):
    """``(new_state, events)`` after one check result. ``force_hard`` is a service failing while its host is down."""
    max_attempts = max(1, int(max_attempts))
    events: List[Event] = []
    good = result in GOOD
    was_good = previous.state is None or previous.state in GOOD
    last_hard = previous.last_hard_state

    if good:
        if not was_good and previous.state_type == 'SOFT':
            state_type, attempt = 'SOFT', min(previous.attempt + 1, max_attempts)
            events.append(Event('soft-recovery', '%s to %s' % (previous.state, result)))
        else:
            state_type, attempt = 'HARD', 1
            if not was_good:
                events.append(Event('recovery', '%s to %s' % (previous.state, result)))
    else:
        if was_good:
            attempt = 1
            state_type = 'HARD' if max_attempts == 1 else 'SOFT'
        elif previous.state_type == 'SOFT':
            attempt = min(previous.attempt + 1, max_attempts)
            state_type = 'HARD' if attempt >= max_attempts else 'SOFT'
        else:
            attempt, state_type = max_attempts, 'HARD'
        if force_hard:
            state_type = 'HARD'

    if state_type == 'HARD':
        if result != last_hard and not (last_hard is None and good):
            events.append(Event('hard', '%s to %s' % (last_hard or 'not yet checked', result)))
        last_hard = result
    elif not good:
        events.append(Event('soft', '%s, attempt %d of %d' % (result, attempt, max_attempts)))

    history = (previous.history + (result,))[-FLAP_WINDOW:]
    percent = flap_percent(history)
    flapping = previous.flapping
    if not flap_detection:
        flapping = False
    elif not flapping and percent >= high_flap:
        flapping = True
        events.append(Event('flapping-start', '%.1f%% state changes' % percent))
    elif flapping and percent < low_flap:
        flapping = False
        events.append(Event('flapping-stop', '%.1f%% state changes' % percent))

    changed = result != previous.state
    return CheckState(result, state_type, attempt, last_hard, history, flapping, percent, now,
                      now if changed else previous.last_change, output), events


def is_stale(state: CheckState, now: float, expected_every: float, extra: float = 60.0) -> bool:
    """A result that should have arrived and has not (HR-D20, HR-D25)."""
    return state.last_check is not None and now - state.last_check > expected_every + extra


def stale(state: CheckState, now: float, kind: str = 'service') -> CheckState:
    """Never OK: unknown, with since when it was last heard."""
    return replace(state, state='UNKNOWN' if kind == 'service' else 'UNREACHABLE', state_type='HARD', note='stale',
                   output='STALE: not heard since %d' % int(state.last_check or 0), last_change=now)


def checks_off(state: CheckState, now: float, kind: str = 'service') -> CheckState:
    """Switched off on this object: unknown, never OK (HR-D21)."""
    return replace(state, state='UNKNOWN' if kind == 'service' else 'UNREACHABLE', state_type='HARD', note='checks off',
                   output='Checks are off for this object.', last_change=now)
