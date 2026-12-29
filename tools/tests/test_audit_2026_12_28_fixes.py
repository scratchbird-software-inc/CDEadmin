"""Back-end defects found by the audit of 28 December 2026 and corrected: each test fails on the old code."""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
for entry in (str(ROOT / 'web'), str(ROOT / 'tools/tests')):
    if entry not in sys.path:
        sys.path.insert(0, entry)


def test_a_replication_observation_reads_the_server_before_it_keeps_a_lag_limit(monkeypatch):
    from pgadmin.cdeadmin.data_developer import repl_routes
    order = []

    class Store:
        def set_lag_seconds(self, *a):
            order.append('set')

        def lag_seconds(self, *a):
            return 60

        def last(self, *a):
            return None

        def record(self, *a):
            order.append('record')

    def refused(*a, **k):
        order.append('discover')
        raise RuntimeError('no access')
    monkeypatch.setattr('pgadmin.cdeadmin.data_developer.routes._discover', refused)
    with pytest.raises(RuntimeError):
        repl_routes.observe_side(None, 1, {'sid': 1, 'label': 'x'}, Store(), lag_seconds=30)
    assert order == ['discover']                                           # nothing was kept for a server the person may not read
