"""SQ-20: the time limit and cancellation, on each of the six engines."""
import sys
import threading
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
for path in (ROOT / 'web', ROOT / 'tools'):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

from pgadmin.cdeadmin.sdk.query_guard import (  # noqa: E402
    Guard, QueryCancelled, QueryTimeout, engine_cancel)
from pgadmin.cdeadmin.providers import query_cancel  # noqa: E402,F401  (registers each engine's cancel call)
from sql_engine_lab import ENGINES, Lab, NotReachable  # noqa: E402

HEAVY = {
    'sqlite': 'WITH RECURSIVE n(x) AS (SELECT 1 UNION ALL SELECT x + 1 FROM n '
              'WHERE x < 2000000000) SELECT COUNT(*) FROM n',
    'duckdb': 'WITH RECURSIVE n(x) AS (SELECT 1 UNION ALL SELECT x + 1 FROM n '
              'WHERE x < 2000000000) SELECT COUNT(*) FROM n',
    'mysql': 'SELECT SLEEP(30)',
    'mariadb': 'SELECT SLEEP(30)',
    'postgresql': 'SELECT pg_sleep(30)',
    'firebird': 'SELECT COUNT(*) FROM rdb$fields a, rdb$fields b, '
                'rdb$fields c, rdb$fields d',
}


def test_the_limit_is_bounded():
    for bad in (0, -1, 3601, True, 'x', None):
        with pytest.raises(ValueError):
            Guard(lambda: None, bad)


def test_a_finished_query_is_not_touched():
    called = []
    assert Guard(lambda: called.append(1), 5).run(lambda: 42) == 42
    assert called == []


@pytest.fixture(params=ENGINES)
def lab(request):
    instance = Lab(request.param)
    try:
        instance.open()
    except NotReachable as exc:
        pytest.skip(str(exc))
    yield instance
    instance.close()


def guard_for(lab, timeout):
    other = None
    if lab.engine in ('mysql', 'mariadb'):
        def other():
            second = Lab(lab.engine)
            second.open()
            return second.connection
    return Guard(engine_cancel(lab.engine, lab.connection, other), timeout)


def test_a_slow_query_is_stopped_at_the_limit(lab):
    started = time.monotonic()
    with pytest.raises(QueryTimeout):
        guard_for(lab, 1.0).run(lambda: lab.run(HEAVY[lab.engine]))
    assert time.monotonic() - started < 15
    # The connection is usable afterwards.
    assert lab.run('SELECT 1' + (' FROM rdb$database'
                                 if lab.engine == 'firebird' else ''))[0][0] == 1


def test_a_slow_query_is_stopped_on_request(lab):
    guard = guard_for(lab, 600)
    threading.Timer(1.0, guard.cancel).start()
    started = time.monotonic()
    with pytest.raises(QueryCancelled):
        guard.run(lambda: lab.run(HEAVY[lab.engine]))
    assert time.monotonic() - started < 15
