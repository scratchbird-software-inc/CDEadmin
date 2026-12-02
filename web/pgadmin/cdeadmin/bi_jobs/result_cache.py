##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""The display result cache (docs/ANALYTICS_MODULE.md AN-EXEC-02): a computed display is reused for the time its result policy sets.

Distinct from the datasource cache (rows copied from a remote engine).  A result is kept per job, display, definition, filters and user, so
one person's filters or access never answer for another's; at most 64 entries (the oldest goes first); a refresh or an edit of the job's data
drops the job's entries; ``bypass`` reads fresh data and replaces the entry.  A time of 0 means never reuse.
"""

from __future__ import annotations

import hashlib
import json
import threading
import time
from collections import OrderedDict
from typing import Any, Callable

DEFAULT_TTL = 300
MAX_TTL = 86400
MAX_ENTRIES = 64


def make_key(job_id: str, user_id: Any, display: dict, filters: Any, version: Any = None) -> tuple[str, str]:
    """(job id, digest of everything that decides the result: the user, the display, the filters and the job's version, so editing the job
    never answers with an older result)."""
    body = json.dumps({'u': user_id, 'd': display, 'f': filters, 'v': version}, sort_keys=True, default=str, separators=(',', ':'))
    return str(job_id), hashlib.sha256(body.encode()).hexdigest()


class ResultCache:
    def __init__(self, *, clock: Callable[[], float] = time.monotonic, max_entries: int = MAX_ENTRIES):
        self._clock, self._max = clock, max_entries
        self._items: OrderedDict[tuple[str, str], tuple[float, Any]] = OrderedDict()
        self._lock = threading.Lock()

    def get(self, key: tuple[str, str]):
        with self._lock:
            hit = self._items.get(key)
            if hit is None:
                return None
            if hit[0] <= self._clock():
                del self._items[key]
                return None
            self._items.move_to_end(key)
            return hit[1]

    def put(self, key: tuple[str, str], value: Any, ttl: int) -> None:
        if not ttl or ttl < 0:
            return
        with self._lock:
            self._items[key] = (self._clock() + min(int(ttl), MAX_TTL), value)
            self._items.move_to_end(key)
            while len(self._items) > self._max:
                self._items.popitem(last=False)

    def run(self, key, ttl: int, compute: Callable[[], Any], *, bypass: bool = False) -> tuple[Any, bool]:
        """``(result, reused)``: the cached result, or the computed one (kept when ``ttl`` is above 0)."""
        if not bypass:
            hit = self.get(key)
            if hit is not None:
                return hit, True
        value = compute()
        self.put(key, value, ttl)
        return value, False

    def drop_job(self, job_id: str) -> int:
        with self._lock:
            gone = [k for k in self._items if k[0] == str(job_id)]
            for k in gone:
                del self._items[k]
            return len(gone)

    def __len__(self) -> int:
        return len(self._items)
