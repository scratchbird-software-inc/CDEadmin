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
    assert answer['handling_built'] is True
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
    monkeypatch.setattr(flask_security, 'current_user', SimpleNamespace(id=5, username='ann', has_permission=lambda p: allowed and p == 'hr.config.import'))
    monkeypatch.setenv('CDEADMIN_HEALTH_STORE_PATH', str(tmp_path / 'health.fdb'))
    monkeypatch.setenv('CDEADMIN_WORK_STORE_PATH', str(tmp_path / 'work.fdb'))                      # an acknowledged problem starts an incident here, never in a real folder
    monkeypatch.setenv('CDEADMIN_JOURNAL_PATH', str(tmp_path / 'journal.fdb'))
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


def test_control_handles_problems_and_asks_the_engine_to_check(tmp_path, monkeypatch):
    import time

    from pgadmin.cdeadmin.health_reporter.store import HealthStore

    monkeypatch.setenv('CDEADMIN_HEALTH_STORE_PATH', str(tmp_path / 'health.fdb'))
    client = _client(tmp_path, monkeypatch, True)
    # the stand-in user holds only hr.config.import; give them every control permission too
    import flask_security
    flask_security.current_user.has_permission = lambda p: p.startswith('hr.')
    store = HealthStore()
    store.replace_configuration(nagios_parse.parse_objects(OBJECTS, 'x.cfg').definitions, [], 'test', time.time())
    now = time.time()
    store.record([
        {'key': 'host:gw', 'now': now, 'state': st.CheckState(state='UP')},
        {'key': 'host:db', 'now': now, 'state': st.CheckState(state='UP')},
        {'key': 'host:app', 'now': now, 'state': st.CheckState(state='UP')},
        {'key': 'service:db/disk', 'now': now, 'state': st.CheckState(state='CRITICAL', last_change=now - 30)},
        {'key': 'service:app/http', 'now': now, 'state': st.CheckState(state='WARNING')}])
    store.close()

    def status():
        return client.get('/cdeadmin/health/status').get_json()['data']
    assert status()['tactical']['unhandled_services'] == 2
    assert client.post('/cdeadmin/health/control/acknowledge', json={'key': 'host:gw'}).status_code == 400      # not a problem
    first = client.post('/cdeadmin/health/control/acknowledge', json={'key': 'service:db/disk', 'comment': 'on it'})
    assert first.status_code == 200
    # an acknowledged problem starts an incident (PM-D8), once: acknowledging again names the open one
    from pgadmin.cdeadmin.work_store.store import WorkStore
    from pgadmin.cdeadmin.work_store.incidents import Incidents
    made = first.get_json()['data']['incident']
    assert made['created'] is True and Incidents(WorkStore()).get(5, made['incident_id'])['alert_ref'] == 'health:service:db/disk'
    assert client.post('/cdeadmin/health/control/acknowledge', json={'key': 'service:db/disk'}).get_json()['data']['incident'] == {'incident_id': made['incident_id'], 'created': False}
    assert status()['tactical']['unhandled_services'] == 1
    # a plain acknowledgement ends when the state changes
    s2 = HealthStore()
    s2.record([{'key': 'service:db/disk', 'now': now, 'state': st.CheckState(state='WARNING')}])
    s2.close()
    assert status()['tactical']['unhandled_services'] == 2
    # downtime on a host with its children hides their problems
    soon, later = now - 10, now + 3600
    assert client.post('/cdeadmin/health/control/downtime', json={'key': 'host:gw', 'start': soon, 'end': later, 'children': True}).status_code == 200
    assert status()['tactical']['unhandled_services'] == 1          # app is a child of gw; db is not
    assert client.post('/cdeadmin/health/control/downtime', json={'key': 'host:db', 'start': later, 'end': soon}).status_code == 400
    found = client.get('/cdeadmin/health/detail/host:gw').get_json()['data']
    assert found['downtimes'] and found['downtimes'][0]['children'] is True
    assert client.delete('/cdeadmin/health/control/downtime', json={'id': found['downtimes'][0]['id']}).status_code == 200
    assert status()['tactical']['unhandled_services'] == 2
    # comments
    assert client.post('/cdeadmin/health/control/comment', json={'key': 'host:db', 'text': ''}).status_code == 400
    made = client.post('/cdeadmin/health/control/comment', json={'key': 'host:db', 'text': 'disk replaced'}).get_json()['data']['id']
    assert client.get('/cdeadmin/health/detail/host:db').get_json()['data']['comments'][0]['text'] == 'disk replaced'
    assert client.delete('/cdeadmin/health/control/comment', json={'id': made}).status_code == 200
    # check now: the engine takes the request once
    assert client.post('/cdeadmin/health/control/check', json={'keys': ['host:db', 'host:nope']}).get_json()['data']['requested'] == 1
    s3 = HealthStore()
    assert s3.take_check_requests() == ['host:db'] and s3.take_check_requests() == []
    s3.close()
    # permissions
    flask_security.current_user.has_permission = lambda p: False
    for path in ('acknowledge', 'comment', 'downtime', 'check'):
        assert client.post('/cdeadmin/health/control/' + path, json={}).status_code == 403


def test_engine_brings_a_forced_check_forward(tmp_path):
    import time

    from pgadmin.cdeadmin.health_reporter.engine import Engine
    from pgadmin.cdeadmin.health_reporter.runner import PluginRunner
    from pgadmin.cdeadmin.health_reporter.store import HealthStore

    store = HealthStore(tmp_path / 'health.fdb')
    resolved = nagios_resolve.resolve(nagios_parse.parse_objects(OBJECTS, 'x.cfg').definitions)
    engine = Engine(model.build(resolved, {}), store, PluginRunner(enabled=False, folders=()), clock=lambda: 5000.0)
    engine.next_check['host:db'] = 9999.0
    store.request_checks(['host:db'], 'ann', time.time())
    engine.tick()
    assert engine.next_check['host:db'] == 5000.0
    engine.close()
    store.close()


def test_configure_views_and_changes_that_cannot_break_the_configuration(tmp_path, monkeypatch):
    import time

    import flask_security
    from pgadmin.cdeadmin.health_reporter.store import HealthStore

    client = _client(tmp_path, monkeypatch, True)
    flask_security.current_user.has_permission = lambda p: p in ('hr.config.import', 'hr.config.edit')
    store = HealthStore()
    store.replace_configuration(nagios_parse.parse_objects(OBJECTS, 'x.cfg').definitions, [], 'test', time.time())
    store.close()
    summary = client.get('/cdeadmin/health/config').get_json()['data']
    assert summary['counts']['by_type']['host'] == 3 and summary['can_edit'] is True and summary['errors'] == 1 and 'service group "web"' in summary['findings'][0]['message']
    names = client.get('/cdeadmin/health/config/names').get_json()['data']
    assert names['host'] == ['app', 'db', 'gw'] and 'c' in names['command']
    hosts = client.get('/cdeadmin/health/config/objects?type=host').get_json()['data']['items']
    assert [h['label'] for h in hosts] == ['gw', 'app', 'db']
    one = client.get('/cdeadmin/health/config/object/%d' % hosts[1]['index']).get_json()['data']
    assert one['attrs']['parents'] == 'gw' and one['effective']['check_command'] == 'c'

    # add a host; edit it; a change that points at a command that does not exist is refused and nothing is written
    added = client.post('/cdeadmin/health/config/object', json={'type': 'host', 'attrs': {'host_name': 'web', 'address': '10.0.0.9', 'check_command': 'c', 'max_check_attempts': '3'}})
    assert added.status_code == 200 and added.get_json()['data']['restart_needed'] is True
    index = added.get_json()['data']['index']
    bad = client.put('/cdeadmin/health/config/object/%d' % index, json={'attrs': {'host_name': 'web', 'address': '10.0.0.9', 'check_command': 'nothing', 'max_check_attempts': '3'}})
    assert bad.status_code == 400 and 'nothing' in bad.get_json()['errormsg']
    assert client.get('/cdeadmin/health/config/object/%d' % index).get_json()['data']['attrs']['check_command'] == 'c'
    assert client.put('/cdeadmin/health/config/object/%d' % index, json={'attrs': {'host_name': 'web', 'address': '10.0.0.10', 'check_command': 'c', 'max_check_attempts': '3'}}).status_code == 200
    period = client.post('/cdeadmin/health/config/object', json={'type': 'timeperiod', 'attrs': {'timeperiod_name': 'late', 'monday': '18:00-09:00'}})
    assert period.status_code == 400 and 'monday' in period.get_json()['errormsg']
    assert client.post('/cdeadmin/health/config/object', json={'type': 'timeperiod', 'attrs': {'timeperiod_name': 'late', 'monday': '09:00-17:00,18:00-24:00'}}).status_code == 200
    # duplicate, then delete the copy; deleting the command everything uses is refused
    assert client.post('/cdeadmin/health/config/object/%d/duplicate' % index, json={'name': 'web2'}).status_code == 200
    assert client.post('/cdeadmin/health/config/object/%d/duplicate' % index, json={'name': ''}).status_code == 400
    items = client.get('/cdeadmin/health/config/objects?type=host').get_json()['data']['items']
    assert [h['label'] for h in items][-2:] == ['web', 'web2']
    assert client.delete('/cdeadmin/health/config/object/%d' % items[-1]['index']).status_code == 200
    command = client.get('/cdeadmin/health/config/objects?type=command').get_json()['data']['items'][0]
    assert client.delete('/cdeadmin/health/config/object/%d' % command['index']).status_code == 400
    # without the edit permission the views still read, the changes are refused
    flask_security.current_user.has_permission = lambda p: False
    assert client.get('/cdeadmin/health/config').get_json()['data']['can_edit'] is False
    assert client.post('/cdeadmin/health/config/object', json={'type': 'host', 'attrs': {'host_name': 'x'}}).status_code == 403


NOTIFY_OBJECTS = OBJECTS + """
define contact {
  contact_name ann
  host_notification_options d,r
  service_notification_options c,r
  host_notification_period 24x7
  service_notification_period 24x7
}
define contact {
  contact_name bob
  host_notification_options d
  service_notification_options w,c
  host_notification_period 24x7
  service_notification_period 24x7
}
define contactgroup {
  contactgroup_name ops
  members ann,bob
}
define timeperiod {
  timeperiod_name 24x7
  monday 00:00-24:00
  tuesday 00:00-24:00
  wednesday 00:00-24:00
  thursday 00:00-24:00
  friday 00:00-24:00
  saturday 00:00-24:00
  sunday 00:00-24:00
}
"""


def test_notification_decisions_follow_options_state_and_suppression():
    from pgadmin.cdeadmin.health_reporter import notify

    defs = nagios_parse.parse_objects(NOTIFY_OBJECTS.replace('define host {', 'define host {\n  contact_groups ops', 1), 'x.cfg').definitions
    config = model.build(nagios_resolve.resolve(defs), {})
    check = config.checks['host:gw']
    assert set(check.contacts) == {'ann', 'bob'}
    now = 1_700_000_000.0
    down = st.CheckState(state='DOWN', state_type='HARD', last_change=now - 5)
    hard = [st.Event('hard', 'UP to DOWN')]
    by = {d['contact']: d for d in notify.decide(config, check, down, hard, now, None)}
    assert by['ann']['outcome'] == by['bob']['outcome'] == 'decided'
    # soft changes never notify; acknowledged and downtime suppress with the reason
    assert notify.decide(config, check, down, [st.Event('soft', 'x')], now, None) == []
    assert {d['reason'] for d in notify.decide(config, check, down, hard, now, None, acknowledged=True)} == {'The problem is acknowledged.'}
    assert 'downtime' in notify.decide(config, check, down, hard, now, None, downtime=True)[0]['reason']
    # a recovery goes only to a contact that takes it, and only when a problem was told
    up = st.CheckState(state='UP', state_type='HARD')
    rec = [st.Event('recovery', 'DOWN to UP')]
    assert notify.decide(config, check, up, rec, now, None)[0]['outcome'] == 'suppressed'
    told = {d['contact']: d['outcome'] for d in notify.decide(config, check, up, rec, now, {'at': now - 60, 'kind': 'problem'})}
    assert told == {'ann': 'decided', 'bob': 'suppressed'}
    # a reminder comes after the interval, and only decided ones are kept
    later = now + check.notify_interval + 1
    again = notify.decide(config, check, down, [], later, {'at': now, 'kind': 'problem'})
    assert {d['kind'] for d in again} == {'reminder'} and all(d['outcome'] == 'decided' for d in again)
    assert notify.decide(config, check, down, [], now + 10, {'at': now, 'kind': 'problem'}) == []
    # a service problem is not told while its host is down
    svc = config.checks['service:db/disk']
    crit = st.CheckState(state='CRITICAL', state_type='HARD', last_change=now)
    quiet = notify.decide(config, svc, crit, hard, now, None, host_state='DOWN')
    assert all(d['outcome'] == 'suppressed' for d in quiet) or quiet == []


def test_engine_logs_who_would_be_told_and_the_screen_reads_it(tmp_path, monkeypatch):
    import time

    import flask_security
    from pgadmin.cdeadmin.health_reporter.engine import Engine
    from pgadmin.cdeadmin.health_reporter.runner import PluginRunner
    from pgadmin.cdeadmin.health_reporter.store import HealthStore

    client = _client(tmp_path, monkeypatch, True)
    flask_security.current_user.has_permission = lambda p: True
    text = NOTIFY_OBJECTS.replace('define host {', 'define host {\n  contact_groups ops')
    store = HealthStore()
    defs = nagios_parse.parse_objects(text, 'x.cfg').definitions
    store.replace_configuration(defs, [], 'test', time.time())
    config = model.build(nagios_resolve.resolve(defs), {})
    engine = Engine(config, store, PluginRunner(enabled=False, folders=()), clock=lambda: 5000.0)
    down = st.CheckState(state='DOWN', state_type='HARD', last_change=4990.0)
    engine._notify([{'key': 'host:gw', 'state': down, 'events': [st.Event('hard', 'UP to DOWN')], 'result': object(), 'now': 5000.0}], 5000.0)
    engine.close()
    store.close()
    rows = client.get('/cdeadmin/health/notifications').get_json()['data']['items']
    assert {(r['contact'], r['outcome']) for r in rows} >= {('ann', 'decided'), ('bob', 'decided')}
    assert rows[0]['delivery'].startswith('not delivered')


def test_a_decided_notice_reaches_the_tray_of_the_linked_user_only():
    from pgadmin.cdeadmin.health_reporter import delivery, notify
    from pgadmin.cdeadmin.user_dashboard.attention import AttentionFeed

    class Memory:
        def __init__(self):
            self.data = {}

        def _get_json(self, scope, key, default):
            return self.data.get((scope, key), default)

        def _put_json(self, scope, key, value):
            self.data[(scope, key)] = value

    text = NOTIFY_OBJECTS.replace('define host {', 'define host {\n  contact_groups ops', 1).replace('contact_name ann', 'contact_name ann\n  _robin_user 7')
    config = model.build(nagios_resolve.resolve(nagios_parse.parse_objects(text, 'x.cfg').definitions), {})
    assert config.contacts['ann'].user == '7' and config.contacts['bob'].user == ''
    feed = AttentionFeed(Memory())
    tray = delivery.TrayDelivery(feed, config)
    check = config.checks['host:gw']
    now = 1_700_000_000.0
    down = st.CheckState(state='DOWN', state_type='HARD', last_change=now - 5, output='no answer')
    got = notify.decide(config, check, down, [st.Event('hard', 'x')], now, None)
    tray.deliver(check, down, got)
    by = {d['contact']: d['delivery'] for d in got}
    assert by['ann'].startswith('delivered to the tray') and by['bob'].startswith('not delivered: the contact is not tied')
    item = feed.items('7')[0]
    assert item['severity'] == 'critical' and item['source'] == 'health_reporter' and 'gw is DOWN: no answer' in item['message']
    assert feed.items('0') == []
    # the same problem again updates the one item; the recovery clears it and leaves the clearing in the feed
    tray.deliver(check, down, notify.decide(config, check, down, [], now + 4000, {'at': now, 'kind': 'problem'}))
    assert len(feed.items('7')) == 1
    up = st.CheckState(state='UP', state_type='HARD')
    tray.deliver(check, up, notify.decide(config, check, up, [st.Event('recovery', 'x')], now + 5000, {'at': now, 'kind': 'problem'}))
    assert feed.items('7')[0]['cleared_at'] and feed.items('7')[0]['clear_message'] == 'gw is UP'


def test_engine_settings_show_every_option_and_change_only_those_the_engine_reads(tmp_path, monkeypatch):
    import time

    import flask_security
    from pgadmin.cdeadmin.health_reporter.store import HealthStore

    client = _client(tmp_path, monkeypatch, True)
    flask_security.current_user.has_permission = lambda p: p in ('hr.config.import', 'hr.config.edit')
    store = HealthStore()
    store.replace_configuration(nagios_parse.parse_objects(OBJECTS, 'x.cfg').definitions, [('interval_length', '60'), ('mystery', '1'), ('log_file', '/x')], 'test', time.time())
    store.close()
    items = {i['name']: i for i in client.get('/cdeadmin/health/config/options').get_json()['data']['items']}
    assert len(items) >= 140 and items['interval_length']['value'] == '60' and items['interval_length']['editable'] is True
    assert items['log_file']['disposition'] == 'Skipped' and items['log_file']['editable'] is False
    assert items['mystery']['disposition'] == 'Unknown'
    put = lambda name, value: client.put('/cdeadmin/health/config/option', json={'name': name, 'value': value})  # noqa: E731
    assert put('interval_length', '30').status_code == 200
    assert put('interval_length', 'x').status_code == 400 and put('interval_length', '0').status_code == 400
    assert put('enable_flap_detection', '2').status_code == 400
    assert put('enable_notifications', '1').status_code == 400          # outward effect: not changeable here
    assert {i['name']: i for i in client.get('/cdeadmin/health/config/options').get_json()['data']['items']}['interval_length']['value'] == '30'
    assert client.delete('/cdeadmin/health/config/option', json={'name': 'interval_length'}).status_code == 200
    assert {i['name']: i for i in client.get('/cdeadmin/health/config/options').get_json()['data']['items']}['interval_length']['value'] is None
    flask_security.current_user.has_permission = lambda p: False
    assert put('interval_length', '30').status_code == 403


def test_switches_turn_checks_and_notices_off_for_one_object_or_all(tmp_path, monkeypatch):
    import time

    import flask_security
    from pgadmin.cdeadmin.health_reporter.engine import Engine
    from pgadmin.cdeadmin.health_reporter.runner import PluginRunner
    from pgadmin.cdeadmin.health_reporter.store import HealthStore

    client = _client(tmp_path, monkeypatch, True)
    flask_security.current_user.has_permission = lambda p: True
    store = HealthStore()
    defs = nagios_parse.parse_objects(NOTIFY_OBJECTS.replace('define host {', 'define host {\n  contact_groups ops'), 'x.cfg').definitions
    store.replace_configuration(defs, [], 'test', time.time())
    config = model.build(nagios_resolve.resolve(defs), {})
    store.close()

    post = lambda **body: client.post('/cdeadmin/health/control/switch', json=body)  # noqa: E731
    assert post(key='host:db', name='active_checks', value=False).status_code == 200
    assert post(key='host:nope', name='active_checks', value=False).status_code == 404
    assert post(key='host:db', name='speed', value=False).status_code == 400
    assert post(key='*', name='notifications', value=False).status_code == 200
    held = client.get('/cdeadmin/health/control/switches').get_json()['data']
    assert held['global'] == {'notifications': False} and held['differs'] == [{'key': 'host:db', 'switches': {'active_checks': False}}]
    assert client.get('/cdeadmin/health/status').get_json()['data']['hosts'][0]['switches'] is not None

    store = HealthStore()
    engine = Engine(config, store, PluginRunner(enabled=False, folders=()), clock=lambda: 9000.0)
    engine.tick()
    db = engine.config.checks['host:db']
    assert engine.on(db, 'active_checks') is False and engine.on(config.checks['host:gw'], 'active_checks') is True
    assert engine.states['host:db'].note == 'checks off' and engine.states['host:db'].state == 'UNREACHABLE'
    assert engine.on(config.checks['host:gw'], 'notifications') is False            # off everywhere beats the object
    down = st.CheckState(state='DOWN', state_type='HARD', last_change=8990.0)
    engine._notify([{'key': 'host:gw', 'state': down, 'events': [st.Event('hard', 'x')], 'result': object(), 'now': 9000.0}], 9000.0)
    assert {r['outcome'] for r in store.notifications()} == {'suppressed'} and 'switched off' in store.notifications()[0]['reason']
    # taking the override away returns to the configured setting
    assert post(key='*', name='notifications', value=None).status_code == 200
    engine.tick()
    assert engine.on(config.checks['host:gw'], 'notifications') is True
    engine.close()
    store.close()
    flask_security.current_user.has_permission = lambda p: p != 'hr.control.switches'
    assert post(key='*', name='notifications', value=False).status_code == 403


def test_engine_view_reports_running_queue_comments_and_downtime(tmp_path, monkeypatch):
    import time

    import flask_security
    from pgadmin.cdeadmin.health_reporter.store import HealthStore

    client = _client(tmp_path, monkeypatch, True)
    flask_security.current_user.has_permission = lambda p: True
    store = HealthStore()
    store.replace_configuration(nagios_parse.parse_objects(OBJECTS, 'x.cfg').definitions, [], 'test', time.time())
    now = time.time()
    from pgadmin.cdeadmin.health_reporter.runner import Outcome
    store.record([{'key': 'host:gw', 'now': now - 30, 'state': st.CheckState(state='UP', last_check=now - 30), 'events': [], 'result': Outcome('OK', 'fine'), 'run': None}])
    store.add_comment('host:gw', 'ann', 'rack moved', now)
    store.add_downtime('host:db', now - 5, now + 600, 'ann', 'patching', False, now)
    store.close()
    answer = client.get('/cdeadmin/health/engine').get_json()['data']
    assert answer['running'] is True and answer['results_recent'] == 1 and answer['checks'] == 5
    assert answer['never_checked'] == 4 and answer['checked'] == 1
    assert answer['queue'][0]['due'] is None and answer['queue'][-1]['key'] == 'host:gw'          # never-checked first, then by due time
    assert answer['comments'][0]['text'] == 'rack moved' and answer['downtimes'][0]['in_force'] is True
    # an engine that has not reported for a while is not called running
    flask_security.current_user.has_permission = lambda p: True
    s2 = HealthStore()
    s2.close()
    monkeypatch.setattr('time.time', lambda: now + 1000)
    assert client.get('/cdeadmin/health/engine').get_json()['data']['running'] is False


def test_reports_work_out_availability_from_hard_changes_and_keep_downtime_apart(tmp_path, monkeypatch):
    import time

    import flask_security
    from pgadmin.cdeadmin.health_reporter.store import HealthStore

    client = _client(tmp_path, monkeypatch, True)
    flask_security.current_user.has_permission = lambda p: True
    store = HealthStore()
    store.replace_configuration(nagios_parse.parse_objects(OBJECTS, 'x.cfg').definitions, [], 'test', time.time())
    start = 1_700_000_000.0
    end = start + 1000
    ev = lambda key, at, kind, detail: store._run(lambda c: store._event(c, key, kind, detail, at))  # noqa: E731
    ev('host:db', start - 500, 'hard', 'not yet checked to UP')
    ev('host:db', start + 200, 'hard', 'UP to DOWN')
    ev('host:db', start + 600, 'recovery', 'DOWN to UP')
    ev('host:gw', start + 400, 'hard', 'not yet checked to UP')
    store.add_downtime('host:db', start + 300, start + 500, 'ann', '', False, start)
    store.close()
    rows = {r['key']: r for r in client.get('/cdeadmin/health/reports/availability?start=%d&end=%d&type=host' % (start, end)).get_json()['data']['rows']}
    db = rows['host:db']
    # up 0-200, down 200-600 of which 200 s in downtime, up 600-1000
    assert db['seconds'] == {'UP': 600, 'DOWN': 200} and db['downtime'] == 200 and db['undetermined'] == 0
    assert db['available'] == 75.0
    gw = rows['host:gw']
    assert gw['undetermined'] == 400 and gw['seconds'] == {'UP': 600} and gw['available'] == 100.0     # unknown time is not up
    assert rows['host:app']['available'] is None and rows['host:app']['undetermined'] == 1000
    alerts = client.get('/cdeadmin/health/reports/alerts?start=%d&end=%d' % (start, end)).get_json()['data']
    assert [i['state'] for i in alerts['items'] if i['key'] == 'host:db'] == ['UP', 'DOWN']
    assert alerts['summary']['by_state'] == {'DOWN': 1} and alerts['summary']['top'][0]['key'] == 'host:db'
    log = client.get('/cdeadmin/health/reports/events?start=%d&end=%d&kinds=hard' % (start, end)).get_json()['data']
    assert log['total'] == 2 and log['items'][0]['at'] > log['items'][-1]['at']
    assert client.get('/cdeadmin/health/reports/availability?start=1&end=999999999').status_code == 400


def test_escalations_change_who_is_told_and_how_often_as_the_notice_count_grows():
    from pgadmin.cdeadmin.health_reporter import notify

    text = NOTIFY_OBJECTS.replace('define host {', 'define host {\n  contacts ann\n  notification_interval 10', 1) + """
define hostescalation {
  host_name gw
  contacts bob
  first_notification 2
  last_notification 3
  notification_interval 2
}
define hostescalation {
  host_name gw
  contacts nobody_here
  first_notification 9
}
"""
    config = model.build(nagios_resolve.resolve(nagios_parse.parse_objects(text, 'x.cfg').definitions), {})
    assert any(f.code == 'escalation-without-contacts' for f in config.findings)
    check = config.checks['host:gw']
    assert check.contacts == ('ann',) and len(config.escalations['host:gw']) == 1
    now = 1_700_000_000.0
    down = st.CheckState(state='DOWN', state_type='HARD', last_change=now - 5)

    def told(number, at, last):
        return {d['contact'] for d in notify.decide(config, check, down, [] if last else [st.Event('hard', 'x')], at, last, number=number) if d['outcome'] == 'decided'}
    assert told(0, now, None) == {'ann'}                                                   # notice 1: the object's contacts
    last = {'at': now, 'kind': 'problem'}
    assert told(1, now + 130, last) == {'bob'}                                              # notice 2: escalated, interval 2 minutes (120 s) beats the object's 10
    assert told(1, now + 100, last) == set()                                                # not yet due
    assert told(3, now + 130, {'at': now, 'kind': 'reminder'}) == set()                     # notice 4: past the range, the object's own 10 minutes apply again
    assert told(3, now + 700, {'at': now, 'kind': 'reminder'}) == {'ann'}                   # and its own contacts


def test_attachments_on_a_host_use_the_shared_routes_and_keep_the_rules(tmp_path, monkeypatch):
    import io
    import time
    from types import SimpleNamespace

    import flask_security
    from flask import Flask
    import pgadmin.user_login_check as login
    from pgadmin.cdeadmin import attachments_api
    from pgadmin.cdeadmin.design_store.service import APP_EXTENSION_KEY, DesignStore
    from pgadmin.cdeadmin.health_reporter import routes
    from pgadmin.cdeadmin.health_reporter.store import HealthStore

    monkeypatch.setattr(login, 'pga_login_required', lambda f: f)
    held = {'attachment.attach', 'attachment.remove'}
    user = SimpleNamespace(username='ann', id=7, has_permission=lambda p: p in held)
    monkeypatch.setattr(flask_security, 'current_user', user)
    monkeypatch.setenv('CDEADMIN_HEALTH_STORE_PATH', str(tmp_path / 'health.fdb'))
    store = HealthStore()
    store.replace_configuration(nagios_parse.parse_objects(OBJECTS, 'x.cfg').definitions, [], 'test', time.time())
    store.close()
    app = Flask('t')
    app.extensions[APP_EXTENSION_KEY] = DesignStore(db_path=tmp_path / 'designs.fdb')
    routes.init_app(app)
    attachments_api.init_app(app)
    client = app.test_client()
    png = b'\x89PNG\r\n\x1a\n' + b'0' * 64
    up = lambda name, data, **form: client.post('/cdeadmin/attachments/file', data={'owner_kind': 'hr.host', 'owner_id': 'host:gw', 'file': (io.BytesIO(data), name), **form}, content_type='multipart/form-data')  # noqa: E731
    made = up('rack.png', png, title='Rack front')
    assert made.status_code == 200 and made.get_json()['data']['kind'] == 'image'
    aid = made.get_json()['data']['id']
    # the item must exist, the kind must be registered, a program is refused whatever it is called
    assert client.post('/cdeadmin/attachments/file', data={'owner_kind': 'hr.host', 'owner_id': 'host:nope', 'file': (io.BytesIO(png), 'a.png')}, content_type='multipart/form-data').status_code == 404
    assert client.get('/cdeadmin/attachments?owner_kind=zz.thing&owner_id=1').status_code == 400
    assert up('tool.png', b'MZ' + b'\0' * 58 + (64).to_bytes(4, 'little') + b'PE\0\0' + b'\0' * 40).status_code == 400
    assert client.post('/cdeadmin/attachments/link', json={'owner_kind': 'hr.host', 'owner_id': 'host:gw', 'url': 'https://vendor.example/drivers', 'title': 'Drivers'}).status_code == 200
    assert client.post('/cdeadmin/attachments/link', json={'owner_kind': 'hr.host', 'owner_id': 'host:gw', 'url': 'javascript:alert(1)', 'title': 'x'}).status_code == 400
    listing = client.get('/cdeadmin/attachments?owner_kind=hr.host&owner_id=host:gw').get_json()['data']
    assert [i['title'] for i in listing['items']] == ['Rack front', 'Drivers'] and listing['can_attach'] is True and listing['can_see_sensitive'] is False
    # an image is shown inline with nothing that could run; a document is only ever a download
    shown = client.get('/cdeadmin/attachments/%s/file' % aid)
    assert shown.data == png and shown.headers['Content-Disposition'].startswith('inline') and shown.headers['X-Content-Type-Options'] == 'nosniff' and 'sandbox' in shown.headers['Content-Security-Policy']
    doc = up('manual.txt', b'<script>alert(1)</script>', title='Manual').get_json()['data']['id']
    got = client.get('/cdeadmin/attachments/%s/file' % doc)
    assert got.headers['Content-Disposition'].startswith('attachment') and got.mimetype == 'application/octet-stream'
    # sensitive attachments are hidden from someone without the permission, and removal needs its own permission
    assert client.post('/cdeadmin/attachments/%s/sensitive' % aid, json={'sensitive': True}).status_code == 200
    assert [i['title'] for i in client.get('/cdeadmin/attachments?owner_kind=hr.host&owner_id=host:gw').get_json()['data']['items']] == ['Drivers', 'Manual']
    assert client.get('/cdeadmin/attachments/%s/file' % aid).status_code == 404
    held.add('attachment.sensitive.view')
    assert len(client.get('/cdeadmin/attachments?owner_kind=hr.host&owner_id=host:gw').get_json()['data']['items']) == 3
    held.discard('attachment.remove')
    assert client.delete('/cdeadmin/attachments/%s' % doc).status_code == 403
    held.add('attachment.remove')
    assert client.delete('/cdeadmin/attachments/%s' % doc).status_code == 200
    held.discard('attachment.attach')
    assert up('b.png', png).status_code == 403
    # service and group owners
    held.add('attachment.attach')
    assert client.post('/cdeadmin/attachments/link', json={'owner_kind': 'hr.service', 'owner_id': 'service:db/disk', 'url': 'https://x.example', 'title': 'Runbook'}).status_code == 200
    assert client.post('/cdeadmin/attachments/link', json={'owner_kind': 'hr.hostgroup', 'owner_id': 'core', 'url': 'https://x.example', 'title': 'Site'}).status_code == 200
    assert client.post('/cdeadmin/attachments/link', json={'owner_kind': 'hr.hostgroup', 'owner_id': 'nogroup', 'url': 'https://x.example', 'title': 'Site'}).status_code == 404


def test_hierarchy_rolls_status_up_without_touching_groups_and_scopes_reports(tmp_path, monkeypatch):
    import time

    import flask_security
    from pgadmin.cdeadmin.health_reporter.store import HealthStore

    client = _client(tmp_path, monkeypatch, True)
    flask_security.current_user.has_permission = lambda p: True
    store = HealthStore()
    store.replace_configuration(nagios_parse.parse_objects(OBJECTS, 'x.cfg').definitions, [], 'test', time.time())
    now = time.time()
    store.record([{'key': 'host:gw', 'now': now, 'state': st.CheckState(state='UP')}, {'key': 'host:app', 'now': now, 'state': st.CheckState(state='UP')},
                  {'key': 'host:db', 'now': now, 'state': st.CheckState(state='UP')},
                  {'key': 'service:app/http', 'now': now, 'state': st.CheckState(state='CRITICAL', state_type='HARD')},
                  {'key': 'service:db/disk', 'now': now, 'state': st.CheckState(state='OK')}])
    store.close()
    put = lambda path, **body: client.put('/cdeadmin/health/hierarchy/' + path, json=body)  # noqa: E731
    post = lambda path, **body: client.post('/cdeadmin/health/hierarchy/' + path, json=body)  # noqa: E731
    assert put('levels', names=['Site', 'Rack']).status_code == 200
    assert put('levels', names=['Site', 'site']).status_code == 400
    site = post('place', name='Oslo').get_json()['data']['id']
    rack = post('place', name='Rack 1', parent=site).get_json()['data']['id']
    assert post('place', name='Rack 1', parent=site).status_code == 400                  # no twin under one parent
    assert post('place', name='', parent=site).status_code == 400 and post('place', name='x', parent='nope').status_code == 400
    assert post('place/%s/objects' % rack, keys=['host:app', 'host:db', 'service:db/disk']).get_json()['data']['placed'] == 2     # only hosts are placed
    tree = client.get('/cdeadmin/health/hierarchy').get_json()['data']
    oslo = tree['places'][0]
    assert oslo['level'] == 'Site' and oslo['children'][0]['level'] == 'Rack' and oslo['children'][0]['depth'] == 1
    assert oslo['rollup']['objects'] == 4 and oslo['rollup']['problems'] == 1 and oslo['rollup']['worst'] == 'CRITICAL'   # app, db and their two services
    assert [h['host'] for h in tree['unplaced']['hosts']] == ['gw'] and tree['unplaced']['rollup']['problems'] == 0
    assert oslo['children'][0]['hosts'][0]['service_problems'] == 1
    # groups are untouched; a place cannot move into itself; one with children cannot be removed
    assert any(g['name'] == 'core' for g in client.get('/cdeadmin/health/status').get_json()['data']['groups'])
    assert put('place/%s' % site, parent=rack).status_code == 400
    assert client.delete('/cdeadmin/health/hierarchy/place/%s' % site).status_code == 400
    assert put('place/%s' % rack, name='Rack 2').status_code == 200
    # reports can be scoped to a place (HR-ORG-07)
    rows = client.get('/cdeadmin/health/reports/availability?place=%s' % rack).get_json()['data']['rows']
    assert {r['key'] for r in rows} == {'host:app', 'host:db', 'service:app/http', 'service:db/disk'}
    for report in ('alerts', 'events'):
        every = client.get('/cdeadmin/health/reports/%s?kinds=hard,soft,recovery,hard-recovery' % report).get_json()['data']['items']
        mine = client.get('/cdeadmin/health/reports/%s?place=%s' % (report, rack)).get_json()['data']['items']
        assert all(i['key'] in {'host:app', 'host:db', 'service:app/http', 'service:db/disk'} for i in mine) and len(mine) <= len(every)
    # removing a place leaves its hosts unplaced
    assert client.delete('/cdeadmin/health/hierarchy/place/%s' % rack).status_code == 200
    assert client.delete('/cdeadmin/health/hierarchy/place/%s' % site).status_code == 200
    assert len(client.get('/cdeadmin/health/hierarchy').get_json()['data']['unplaced']['hosts']) == 3
    flask_security.current_user.has_permission = lambda p: False
    assert post('place', name='x').status_code == 403


FLEX_OBJECTS = """
define command {
  command_name ping
  command_line /bin/true
}
define command {
  command_name restart
  command_line /bin/restart $HOSTNAME$
}
define timeperiod {
  timeperiod_name always
  monday 00:00-24:00
}
define host {
  host_name gw
  address 10.0.0.1
  check_command ping
  max_check_attempts 2
  check_interval 5
  retry_interval 1
  check_period always
  event_handler restart
}
define service {
  host_name gw
  service_description web
  check_command ping
  max_check_attempts 2
  check_interval 5
  retry_interval 1
  check_period always
}
"""


def test_passive_results_flexible_downtime_event_handlers_and_scoped_reports(tmp_path, monkeypatch):
    import time

    import flask_security
    from pgadmin.cdeadmin.health_reporter import runner as run_mod
    from pgadmin.cdeadmin.health_reporter.engine import Engine
    from pgadmin.cdeadmin.health_reporter.runner import PluginRunner
    from pgadmin.cdeadmin.health_reporter.store import HealthStore

    client = _client(tmp_path, monkeypatch, True)
    held = {'hr.control.downtime', 'hr.control.switches', 'hr.config.edit'}
    flask_security.current_user.has_permission = lambda p: p in held
    store = HealthStore()
    defs = nagios_parse.parse_objects(FLEX_OBJECTS, 'x.cfg').definitions
    store.replace_configuration(defs, [], 'test', time.time())
    config = model.build(nagios_resolve.resolve(defs), {})
    store.close()
    assert config.checks['host:gw'].handler == 'restart'
    base = '/cdeadmin/health/control/'
    post = lambda path, **body: client.post(base + path, json=body)  # noqa: E731
    # a passive result needs its own permission and a state that fits the kind of object
    assert post('passive', key='service:gw/web', state='CRITICAL', output='disk gone').status_code == 403
    held.add('hr.control.passive')
    assert post('passive', key='service:gw/web', state='DOWN').status_code == 400
    assert post('passive', key='host:gw', state='WARNING').status_code == 400
    assert post('passive', key='service:nope/x', state='OK').status_code == 404
    assert post('passive', key='service:gw/web', state='2', output='disk gone').status_code == 200
    # the engine takes it in with nothing run, and drops it when passive checks are switched off for the object
    store = HealthStore()
    engine = Engine(config, store, PluginRunner(enabled=False, folders=()), clock=lambda: 10000.0)
    engine.tick()
    assert engine.states['service:gw/web'].state == 'CRITICAL' and 'passive' in engine.states['service:gw/web'].output and engine.states['service:gw/web'].state_type == 'SOFT'
    assert post('switch', key='service:gw/web', name='passive_checks', value=False).status_code == 200
    assert post('passive', key='service:gw/web', state='OK').status_code == 200
    engine.tick()
    assert engine.states['service:gw/web'].state == 'CRITICAL' and store.take_passive() == []
    # flexible downtime waits, then starts when the problem is there and lasts its duration from then
    now = time.time()
    far = post('downtime', key='service:gw/web', start=now - 100, end=now + 7200, flexible=True, duration=30, comment='x')
    assert far.status_code == 400
    made = post('downtime', key='service:gw/web', start=now - 100, end=now + 7200, flexible=True, duration=1800, comment='patching')
    assert made.status_code == 200
    eng = client.get('/cdeadmin/health/engine').get_json()['data']
    assert [d['flexible'] for d in eng['downtimes']] == [True] and store.downtimes(now) == []
    engine.clock = lambda: now
    engine._flexible(now)
    started = store.downtimes(now + 1)
    assert len(started) == 1 and started[0]['key'] == 'service:gw/web' and abs(started[0]['end'] - started[0]['start'] - 1800) < 1 and store.flexible_downtimes() == []
    # a waiting one can be cancelled; one past its window never starts
    waiting = post('downtime', key='host:gw', start=now - 10, end=now + 600, flexible=True, duration=120).get_json()['data']['id']
    assert client.delete(base + 'downtime', json={'id': waiting}).status_code == 200 and store.flexible_downtimes() == []
    # an event handler runs only with command execution on, on a state change, and is logged
    ran = []

    class Fake:
        enabled = True

        def run(self, line, macros, **kw):
            ran.append((line, macros.get('HOSTNAME')))
            return run_mod.Outcome('OK', 'restarted')
    engine.runner = Fake()
    record = [{'key': 'host:gw', 'state': st.CheckState(state='DOWN', state_type='HARD'), 'events': [st.Event('hard', 'UP to DOWN')], 'now': now}]
    engine.runner = PluginRunner(enabled=False, folders=())
    engine._handlers(record, now)
    assert ran == []
    engine.runner = Fake()
    engine._handlers(record, now)
    assert ran and ran[0][1] == 'gw' and any(e['kind'] == 'handler' and 'restarted' in e['detail'] for e in store.events_between(0, now + 10, None, 'host:gw', 50))
    engine.switches = {'host:gw': {'event_handlers': False}}
    ran.clear()
    engine._handlers(record, now)
    assert ran == []
    engine.close()
    store.close()


def test_a_report_reads_health_reporter_availability_and_alerts_through_the_health_source(tmp_path, monkeypatch):
    import time

    import pytest

    import flask_security
    from pgadmin.cdeadmin.health_reporter.routes import load
    from pgadmin.cdeadmin.health_reporter.store import HealthStore
    from pgadmin.cdeadmin.report_templates.model import normalize
    from pgadmin.cdeadmin.report_templates.preview import SourceUnavailable
    from pgadmin.cdeadmin.report_templates.sources import ReportSources, health_adapter

    _client(tmp_path, monkeypatch, True)
    flask_security.current_user.has_permission = lambda p: True
    store = HealthStore()
    store.replace_configuration(nagios_parse.parse_objects(OBJECTS, 'x.cfg').definitions, [], 'test', time.time())
    end = 1_700_001_000.0
    ev = lambda key, at, kind, detail: store._run(lambda c: store._event(c, key, kind, detail, at))  # noqa: E731
    ev('host:db', end - 85000, 'hard', 'not yet checked to UP')
    ev('host:db', end - 800, 'hard', 'UP to DOWN')
    ev('host:db', end - 400, 'recovery', 'DOWN to UP')
    store.close()
    sources = ReportSources(health=health_adapter(HealthStore, load, clock=lambda: end))
    columns, rows = sources.provider({'kind': 'health', 'report': 'availability', 'days': 1})
    assert columns[:3] == ['Object', 'Kind', 'Available (%)'] and len(columns) == 6
    db = next(r for r in rows if r[0] == 'db' or 'db' in r[0])
    assert float(db[2]) < 100.0 and int(db[3]) == 7                                     # 400 s down, shown in whole minutes
    never = [r for r in rows if r[2] == '']                                              # an object never checked has no percentage: it is not called up
    assert never and all(int(r[5]) >= 1400 for r in never)
    columns, rows = sources.provider({'kind': 'health', 'report': 'alerts', 'days': 1})
    assert columns == ['When (UTC)', 'Object', 'Event', 'State', 'Detail'] and [r[3] for r in rows if r[1] == 'host:db'][:2] == ['UP', 'DOWN']
    with pytest.raises(SourceUnavailable):
        ReportSources().provider({'kind': 'health', 'report': 'alerts', 'days': 1})
    assert normalize({'name': 'T', 'blocks': [{'type': 'table', 'source': {'kind': 'health', 'report': 'alerts', 'days': 30}, 'columns': [{'field': 'When (UTC)'}]}]})['blocks'][0]['source'] == {
        'kind': 'health', 'report': 'alerts', 'days': 30}
    with pytest.raises(Exception, match='availability, alerts or trends'):
        normalize({'name': 'T', 'blocks': [{'type': 'table', 'source': {'kind': 'health', 'report': 'forecast'}, 'columns': [{'field': 'x'}]}]})


def test_a_report_reads_health_trends_one_row_for_each_object_and_day_and_refuses_more_than_ninety_days(tmp_path, monkeypatch):
    import time

    import pytest

    import flask_security
    from pgadmin.cdeadmin.health_reporter.routes import load
    from pgadmin.cdeadmin.health_reporter.store import HealthStore
    from pgadmin.cdeadmin.report_templates.preview import SourceUnavailable
    from pgadmin.cdeadmin.report_templates.sources import ReportSources, health_adapter

    _client(tmp_path, monkeypatch, True)
    flask_security.current_user.has_permission = lambda p: True
    store = HealthStore()
    store.replace_configuration(nagios_parse.parse_objects(OBJECTS, 'x.cfg').definitions, [], 'test', time.time())
    end = 1_700_000_000.0
    ev = lambda key, at, kind, detail: store._run(lambda c: store._event(c, key, kind, detail, at))  # noqa: E731
    ev('host:db', end - 3 * 86400 - 100, 'hard', 'not yet checked to UP')
    ev('host:db', end - 86400 - 3000, 'hard', 'UP to DOWN')
    ev('host:db', end - 86400 - 1200, 'recovery', 'DOWN to UP')
    store.close()
    sources = ReportSources(health=health_adapter(HealthStore, load, clock=lambda: end))
    columns, rows = sources.provider({'kind': 'health', 'report': 'trends', 'days': 3})
    assert columns == ['Day (UTC)', 'Object', 'Kind', 'Available (%)', 'Scheduled downtime (min)', 'Unknown time (min)']
    days = sorted({r[0] for r in rows})
    assert len(days) == 3 and days == sorted(days)
    db = {r[0]: r for r in rows if 'db' in r[1]}
    assert float(db[days[1]][3]) < 100.0 and float(db[days[2]][3]) == 100.0           # the outage is on the second day only
    with pytest.raises(SourceUnavailable, match='at most 90'):
        sources.provider({'kind': 'health', 'report': 'trends', 'days': 91})
