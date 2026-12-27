"""Health Reporter Status projection (docs/HEALTH_REPORTER.md 5.6, HR-D24) and its routes."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT / 'web') not in sys.path:
    sys.path.insert(0, str(ROOT / 'web'))

from pgadmin.cdeadmin.health_reporter import model, nagios_parse, nagios_resolve, state as st, status_views  # noqa: E402

OBJECTS = '''
define command {
  command_name c
  command_line $USER1$/x
}
define host {
  host_name gw
  address 10.0.0.1
  check_command c
  max_check_attempts 3
  hostgroups core
}
define host {
  host_name app
  address 10.0.0.2
  check_command c
  parents gw
  max_check_attempts 3
  hostgroups core
}
define host {
  host_name db
  address 10.0.0.3
  check_command c
  max_check_attempts 3
}
define service {
  host_name app
  service_description http
  check_command c
  max_check_attempts 3
  servicegroups web
}
define service {
  host_name db
  service_description disk
  check_command c
  max_check_attempts 3
}
define hostgroup {
  hostgroup_name core
  members db
}
'''


def build(states, now=1000.0):
    definitions = nagios_parse.parse_objects(OBJECTS, 'x.cfg').definitions
    resolved = nagios_resolve.resolve(definitions)
    config = model.build(resolved, {})
    return status_views.build(config, states, resolved, now), config


def test_counts_unhandled_and_groups():
    saved = {
        'host:gw': st.CheckState(state='DOWN', state_type='HARD', attempt=3, last_change=900.0),
        'host:app': st.CheckState(state='UNREACHABLE', state_type='HARD', last_change=950.0),
        'host:db': st.CheckState(state='UP'),
        'service:app/http': st.CheckState(state='CRITICAL', state_type='SOFT', attempt=1),
        'service:db/disk': st.CheckState(state='WARNING', state_type='HARD'),
    }
    answer, _config = build(saved)
    t = answer['tactical']
    assert t['hosts']['DOWN'] == 1 and t['hosts']['UNREACHABLE'] == 1 and t['hosts']['UP'] == 1
    assert t['services']['CRITICAL'] == 1 and t['services']['WARNING'] == 1
    assert t['soft'] == 1
    # app's service is not unhandled: its host is not UP (HR-D24); db's disk warning is.
    assert t['unhandled_services'] == 1
    assert answer['outages'] == [{'host': 'gw', 'hidden': ['app']}]
    core = next(g for g in answer['groups'] if g['name'] == 'core')
    assert core['members'] == 3 and core['worst'] == 'DOWN'
    assert answer['handling_built'] is False
    assert answer['hosts'][0]['host'] == 'gw' and answer['hosts'][0]['duration'] == 100


def test_unchecked_objects_are_pending():
    answer, _config = build({})
    assert answer['tactical']['hosts']['PENDING'] == 3
    assert all(r['state'] == 'PENDING' and not r['problem'] for r in answer['hosts'])


def test_routes_read_the_store(tmp_path, monkeypatch):
    import time

    import pgadmin.user_login_check as login
    from flask import Flask
    from pgadmin.cdeadmin.health_reporter import routes
    from pgadmin.cdeadmin.health_reporter.store import HealthStore

    monkeypatch.setattr(login, 'pga_login_required', lambda f: f)
    monkeypatch.setenv('CDEADMIN_HEALTH_STORE_PATH', str(tmp_path / 'health.fdb'))
    store = HealthStore()
    store.replace_configuration(nagios_parse.parse_objects(OBJECTS, 'x.cfg').definitions, [], 'test', time.time())
    store.record([{'key': 'host:gw', 'now': time.time(), 'events': [st.Event('hard', 'went down')],
                   'state': st.CheckState(state='DOWN', attempt=3, output='no reply', last_change=time.time() - 60)}])
    store.close()
    app = Flask('t')
    routes.init_app(app)
    client = app.test_client()
    data = client.get('/cdeadmin/health/status').get_json()['data']
    assert data['configured'] and data['tactical']['hosts']['DOWN'] == 1 and data['tactical']['hosts']['PENDING'] == 2
    found = client.get('/cdeadmin/health/detail/host:gw').get_json()['data']
    assert found['row']['state'] == 'DOWN' and found['events'][0]['detail'] == 'went down'
    assert client.get('/cdeadmin/health/detail/host:nope').status_code == 404


def _client(tmp_path, monkeypatch, allowed):
    from types import SimpleNamespace

    import flask_security
    import pgadmin.user_login_check as login
    from flask import Flask
    from pgadmin.cdeadmin.health_reporter import routes

    monkeypatch.setattr(login, 'pga_login_required', lambda f: f)
    monkeypatch.setattr(flask_security, 'current_user', SimpleNamespace(username='ann', has_permission=lambda p: allowed and p == 'hr.config.import'))
    monkeypatch.setenv('CDEADMIN_HEALTH_STORE_PATH', str(tmp_path / 'health.fdb'))
    app = Flask('t')
    routes.init_app(app)
    return app.test_client()


def _write_config(folder):
    (folder / 'hosts.cfg').write_text(OBJECTS)
    (folder / 'nagios.cfg').write_text('cfg_file=hosts.cfg\ninterval_length=60\n')
    return str(folder / 'nagios.cfg')


def test_import_needs_the_permission_previews_without_keeping_and_exports(tmp_path, monkeypatch):
    import io
    import zipfile

    main = _write_config(tmp_path)
    denied = _client(tmp_path, monkeypatch, False)
    assert denied.post('/cdeadmin/health/import', json={'path': main}).status_code == 403
    assert denied.get('/cdeadmin/health/export').status_code == 403

    from pgadmin.cdeadmin.health_reporter import routes
    client = _client(tmp_path, monkeypatch, True)
    assert client.post('/cdeadmin/health/import', json={'path': str(tmp_path / 'missing.cfg')}).status_code == 400
    preview = client.post('/cdeadmin/health/import', json={'path': main}).get_json()['data']
    assert preview['applied'] is False and preview['counts']['checks'] == 5
    assert client.get('/cdeadmin/health/status').get_json()['data']['configured'] is False      # a preview keeps nothing
    assert client.get('/cdeadmin/health/export').status_code == 404
    done = client.post('/cdeadmin/health/import', json={'path': main, 'apply': True}).get_json()['data']
    assert done['applied'] is True
    assert client.get('/cdeadmin/health/status').get_json()['data']['configured'] is True
    answer = client.get('/cdeadmin/health/export')
    names = zipfile.ZipFile(io.BytesIO(answer.data)).namelist()
    assert 'nagios.cfg' in names and 'host.cfg' in names and routes.IMPORT == 'hr.config.import'
