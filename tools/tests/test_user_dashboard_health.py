import sys
from pathlib import Path
from types import SimpleNamespace

sys.path[:0] = [str(Path(__file__).resolve().parents[2] / 'web')]
from pgadmin.cdeadmin.user_dashboard.health import database_health, status_of  # noqa: E402
from pgadmin.cdeadmin.user_dashboard.summary import _database_health  # noqa: E402
from pgadmin.cdeadmin.user_dashboard.tiles import database_health_status_view  # noqa: E402


def snapshot(state='collecting', age=1, **sample):
    return {'state': state, 'sample_age_seconds': age, 'stale_after_seconds': 15,
            'samples': [{'ended_at': 'now', 'status': 'available', 'service_probe': {'status': 'completed'}, **sample}]}


def test_status_is_never_invented():
    assert status_of({}) == 'unknown'
    assert status_of({'state': 'disabled', 'samples': []}) == 'unknown'
    assert status_of(snapshot()) == 'ok'
    assert status_of(snapshot(service_probe={'status': 'not-completed'})) == 'unknown'
    assert status_of(snapshot(service_probe={}, transaction_refresh={'status': 'completed'})) == 'ok'
    assert status_of(snapshot(age=60)) == 'stale'
    assert status_of(snapshot(age=None)) == 'stale'
    assert status_of(snapshot(state='stopped')) == 'stale'
    assert status_of(snapshot(status='unavailable')) == 'failed'
    assert status_of(snapshot(error_type='PermissionError')) == 'permission_limited'
    assert status_of({'state': 'authorization-denied'}) == 'permission_limited'


def test_rows_are_worst_first_and_findings_only_when_current():
    host = SimpleNamespace(observed=lambda user: iter([
        {'server_id': 1, 'name': 'b', 'database': None, 'engine': 'mysql',
         'snapshot': snapshot(findings=[{}, {}])},
        {'server_id': 2, 'name': 'a', 'database': 'x', 'engine': 'sqlite',
         'snapshot': snapshot(age=99, findings=[{}])}]))
    data = database_health([host], 7)
    assert [(row['server_id'], row['status'], row['findings']) for row in data['rows']] == [
        (2, 'stale', None), (1, 'ok', 2)]
    assert data['monitored'] == 2 and data['counts']['stale'] == 1


def test_the_tile_says_why_it_is_empty_and_locked_mode_names_nothing():
    from datetime import datetime, timezone
    now = datetime.now(timezone.utc)
    assert 'No monitoring collection' in _database_health(now, lambda: database_health([], 1))['reason']
    assert _database_health(now, None)['status'] == 'unavailable'
    locked = database_health_status_view({'monitored': 1, 'counts': {'ok': 1}, 'rows': [{'name': 'secret'}]})
    assert 'secret' not in repr(locked) and locked['monitored'] == 1


def test_the_real_host_lists_only_this_users_switched_on_collections(monkeypatch):
    import threading
    from contextlib import nullcontext
    from types import SimpleNamespace
    import config  # noqa: F401 - the model needs the application settings.
    import pgadmin.model
    from pgadmin.cdeadmin.workspace.monitoring_host import MonitoringHost

    server = SimpleNamespace(name='Shop', endpoint_profile=SimpleNamespace(
        database_targets=[SimpleNamespace(id='t1', display_name='sales')]))

    class Query:
        def filter_by(self, id, user_id):
            return SimpleNamespace(first=lambda: server if (id, user_id) == (7, 1) else None)

    monkeypatch.setattr(pgadmin.model, 'Server', SimpleNamespace(query=Query()))
    host = object.__new__(MonitoringHost)
    host._lock = threading.RLock()
    host._grants = {(1, 7, 't1'): object(), (1, 99, 't1'): object(), (2, 7, 't1'): object()}
    host.app = SimpleNamespace(app_context=nullcontext)
    host.snapshot = lambda owner, sid, target: {'samples': []}
    assert list(host.observed(1)) == [{'server_id': 7, 'name': 'Shop', 'database': 'sales', 'engine': 'firebird',
                                       'snapshot': {'samples': []}}]
