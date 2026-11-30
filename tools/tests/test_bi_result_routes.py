"""HTTP routes for the per-user BI result allowance."""
import pytest
import test_cdeadmin_relational_providers  # noqa: F401
from flask import Flask

from pgadmin.cdeadmin.design_store.identifiers import uuid7
from pgadmin.cdeadmin.design_store.result_routes import result_store_for_app
from pgadmin.cdeadmin.design_store.routes import init_app as init_routes_app

BASE = '/cdeadmin/api/results'


def _app(tmp_path):
    app = Flask(__name__)
    app.secret_key = 'test-secret-key'
    app.config['TESTING'] = True
    app.config['LOGIN_DISABLED'] = True
    app.config['CDEADMIN_DESIGN_STORE_PATH'] = str(tmp_path / 'routes.fdb')
    init_routes_app(app)
    return app


def _fill(app, user, count=1):
    store = result_store_for_app(app)
    for index in range(count):
        store.store_result(design_id=uuid7(), design_version=1, params_sha256=f'p{index}',
                           columns=['i'], rows=[[n] for n in range(50)], created_by=user)
    return store


@pytest.fixture
def desktop(monkeypatch):
    import config
    monkeypatch.setattr(config, 'SERVER_MODE', False, raising=False)


@pytest.fixture(autouse=True)
def results_file(tmp_path, monkeypatch):
    monkeypatch.setenv('CDEADMIN_RESULT_STORE_PATH', str(tmp_path / 'bi_results.fdb'))


def test_usage_limit_and_clear_in_desktop_mode(tmp_path, desktop):
    app = _app(tmp_path)
    client = app.test_client()
    _fill(app, user=1, count=2)
    _fill(app, user=7)

    mine = client.get(f'{BASE}/usage').get_json()['data']
    assert mine['user_id'] == 1 and mine['results'] == 2 and mine['used_bytes'] > 0
    assert client.get(f'{BASE}/usage?user_id=7').get_json()['data']['results'] == 1
    assert client.get(f'{BASE}/usage?user_id=x').status_code == 400

    set_user = client.put(f'{BASE}/limit', json={'user_id': 7, 'limit_bytes': 1234})
    assert set_user.get_json()['data'] == {'user_id': 7, 'limit_bytes': 1234}
    assert client.get(f'{BASE}/usage?user_id=7').get_json()['data']['limit_bytes'] == 1234
    default = client.put(f'{BASE}/limit', json={'limit_bytes': 4321}).get_json()['data']
    assert default['limit_bytes'] == 4321
    assert client.get(f'{BASE}/usage').get_json()['data']['limit_bytes'] == 4321
    assert client.put(f'{BASE}/limit', json={'limit_bytes': -1}).status_code == 400
    client.put(f'{BASE}/limit', json={'user_id': 7, 'limit_bytes': None})   # remove the override
    assert client.get(f'{BASE}/usage?user_id=7').get_json()['data']['limit_bytes'] == 4321

    assert client.delete(BASE, json={}).status_code == 400                   # needs the typed word
    cleared = client.delete(BASE, json={'confirm': 'CLEAR'}).get_json()['data']
    assert cleared['removed'] == 2 and cleared['freed_bytes'] > 0
    assert client.get(f'{BASE}/usage').get_json()['data']['results'] == 0
    assert client.get(f'{BASE}/usage?user_id=7').get_json()['data']['results'] == 1
    other = client.delete(BASE, json={'confirm': 'CLEAR', 'user_id': 7}).get_json()['data']
    assert other['removed'] == 1


def test_a_non_administrator_cannot_set_an_allowance_or_touch_others(tmp_path, monkeypatch):
    import config
    monkeypatch.setattr(config, 'SERVER_MODE', True, raising=False)
    app = _app(tmp_path)
    client = app.test_client()                      # anonymous: user 1, no administrator role
    _fill(app, user=1)
    _fill(app, user=7)
    assert client.get(f'{BASE}/usage').status_code == 200
    assert client.get(f'{BASE}/usage?user_id=1').status_code == 200
    assert client.get(f'{BASE}/usage?user_id=7').status_code == 403
    assert client.put(f'{BASE}/limit', json={'limit_bytes': 1}).status_code == 403
    assert client.delete(BASE, json={'confirm': 'CLEAR', 'user_id': 7}).status_code == 403
    assert client.delete(BASE, json={'confirm': 'CLEAR'}).status_code == 200  # your own is fine
    assert result_store_for_app(app).usage(7)['results'] == 1
