"""The user dashboard's tile data (docs/USER_DASHBOARD.md section 4; item 15)."""
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
WEB = ROOT / 'web'
if str(WEB) not in sys.path:
    sys.path.insert(0, str(WEB))

from pgadmin.cdeadmin.connection_state import ConnectionStateService  # noqa: E402
from pgadmin.cdeadmin.user_dashboard import TILE_IDS, build_summary  # noqa: E402

NOW = datetime(2026, 12, 3, 12, 0, 0, tzinfo=timezone.utc)
USER = {'name': 'D. Calford', 'signed_in_at': NOW - timedelta(hours=3, minutes=12),
        'last_sign_in': NOW - timedelta(days=1, hours=18)}


def states():
    svc = ConnectionStateService(clock=lambda: NOW)
    svc.define('orders', 'postgresql', 'Orders', user_id=1, environment_tag='Production', verification_state='verified')
    svc.define('billing', 'mysql', 'Billing', user_id=1, verification_state='verified')
    svc.define('other', 'mysql', 'Not mine', user_id=2, verification_state='verified')
    svc.report('orders', 'opened')
    svc.report('billing', 'opened')
    svc.report('billing', 'dropped', error='lost')
    return svc


def test_every_tile_answers_in_the_same_shape():
    data = build_summary(user=USER, user_id=1, connection_state=states(), now=NOW)
    assert data['as_of'] == '2026-12-03T12:00:00.000000Z'
    assert set(data['tiles']) == set(TILE_IDS)
    for tile in data['tiles'].values():
        assert set(tile) == {'status', 'as_of', 'data', 'reason'}
        assert tile['as_of'] == data['as_of']


def test_the_session_tile():
    tile = build_summary(user=USER, user_id=1, connection_state=states(), now=NOW)['tiles']['session']
    assert tile['status'] == 'ok'
    assert tile['data']['name'] == 'D. Calford'
    assert tile['data']['session_seconds'] == 3 * 3600 + 12 * 60
    assert tile['data']['signed_in_at'] == '2026-12-03T08:48:00.000000Z'
    assert tile['data']['last_sign_in'] == '2026-12-01T18:00:00.000000Z'
    bare = build_summary(user={'name': ''}, user_id=1, connection_state=states(), now=NOW)['tiles']['session']
    assert bare['data']['session_seconds'] is None and bare['data']['last_sign_in'] is None


def test_the_connections_tile_counts_the_users_connections_and_lists_attention():
    tile = build_summary(user=USER, user_id=1, connection_state=states(), now=NOW)['tiles']['connections']
    data = tile['data']
    assert (data['defined'], data['connected'], data['dropped']) == (2, 1, 1)
    assert data['needs_attention'] == 1 and data['engines_in_use'] == 2
    assert [i['name'] for i in data['items']] == ['Billing']
    assert data['items'][0]['severity'] == 'warning'
    assert build_summary(user=USER, user_id=2, connection_state=states(), now=NOW)['tiles']['connections']['data']['defined'] == 1


def test_an_unreadable_source_is_unavailable_never_zero():
    class Broken:
        def summary(self, user_id):
            raise RuntimeError('down')
    tile = build_summary(user=USER, user_id=1, connection_state=Broken(), now=NOW)['tiles']['connections']
    assert tile['status'] == 'unavailable' and tile['data'] == {} and 'could not be read' in tile['reason']


def test_quick_starts_are_the_four_the_specification_names():
    tile = build_summary(user=USER, user_id=1, connection_state=states(), now=NOW)['tiles']['quick_starts']
    assert [a['id'] for a in tile['data']['actions']] == ['new_query', 'new_job', 'connect', 'open_last_project']


def test_my_work_says_it_is_not_connected_until_something_feeds_it():
    tile = build_summary(user=USER, user_id=1, connection_state=states(), now=NOW)['tiles']['my_work']
    assert tile['status'] == 'unavailable' and 'not connected' in tile['reason'] and tile['data'] == {}
    fed = build_summary(user=USER, user_id=1, connection_state=states(), now=NOW,
                        recent_work=lambda: [{'kind': 'sql', 'title': 'month_end.sql'}])['tiles']['my_work']
    assert fed['status'] == 'ok' and fed['data']['recent'][0]['title'] == 'month_end.sql'
    broken = build_summary(user=USER, user_id=1, connection_state=states(), now=NOW,
                           recent_work=lambda: 1 / 0)['tiles']['my_work']
    assert broken['status'] == 'unavailable' and 'could not be read' in broken['reason']


def test_the_route_is_registered_with_the_workspace():
    source = (WEB / 'pgadmin' / 'cdeadmin' / 'workspace' / 'service.py').read_text()
    assert 'init_user_dashboard_routes(app)' in source
    routes = (WEB / 'pgadmin' / 'cdeadmin' / 'user_dashboard' / 'routes.py').read_text()
    assert "'/cdeadmin/user_dashboard/summary'" in routes and '@pga_login_required' in routes
    assert 'states.sync(definitions_for_user(user_id))' in routes
