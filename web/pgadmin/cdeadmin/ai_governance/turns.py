#########################################################################
#
# CDEadmin AI governance on the host: turns in flight.
#
# A page may name a question with a turn id so it can cancel it. The host keeps the flag, per user, in memory: a turn
# is only in flight while a request is being served, so nothing is stored. Cancelling asks the loop to stop before its
# next model call or tool call; a call already running finishes, but the cancelled turn is not recorded and its
# answer is not returned. A person can cancel only their own turn.
#
#########################################################################

from __future__ import annotations

import threading
import time

from .common import platform_value

#: A cancel that arrives before its turn starts is kept this long.
EARLY_CANCEL_SECONDS = 300.0


class Turns:
    def __init__(self, *, clock=time.monotonic):
        self._clock = clock
        self._lock = threading.Lock()
        self._running: dict[tuple[str, str], bool] = {}
        self._early: dict[tuple[str, str], float] = {}

    @staticmethod
    def _key(turn_id, user_id) -> tuple[str, str]:
        return (str(user_id), platform_value(turn_id, 'AI turn', 64))

    def begin(self, turn_id, user_id) -> bool:
        """Register a turn; returns True when a cancel for it had already arrived."""
        key = self._key(turn_id, user_id)
        with self._lock:
            now = self._clock()
            self._early = {k: t for k, t in self._early.items() if now - t < EARLY_CANCEL_SECONDS}
            early = self._early.pop(key, None) is not None
            self._running[key] = early
            return early

    def cancel(self, turn_id, user_id) -> dict:
        key = self._key(turn_id, user_id)
        with self._lock:
            if key in self._running:
                self._running[key] = True
                return {'turnId': key[1], 'cancelled': True, 'running': True}
            self._early[key] = self._clock()
            return {'turnId': key[1], 'cancelled': True, 'running': False}

    def cancelled(self, turn_id, user_id) -> bool:
        with self._lock:
            return self._running.get(self._key(turn_id, user_id), False)

    def end(self, turn_id, user_id) -> None:
        with self._lock:
            self._running.pop(self._key(turn_id, user_id), None)
