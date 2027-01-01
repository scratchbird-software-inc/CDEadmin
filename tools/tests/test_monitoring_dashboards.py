"""The monitoring dashboards made on the host, compared with what the former browser code wrote, and what a published layout may hold."""
import hashlib
import json
from pathlib import Path
from types import SimpleNamespace as NS

import flask
import pytest

from pgadmin.cdeadmin.workspace.assets import ProjectAssetError
from pgadmin.cdeadmin.workspace.diagram_edit import Source
from pgadmin.cdeadmin.workspace.monitoring_dashboards import host as dashboard_host, postgresql, standard
from pgadmin.cdeadmin.workspace.monitoring_dashboards.panels import bound, files, observations, panel, too_large
from pgadmin.cdeadmin.workspace.monitoring_dashboards.publication import bind, draft, validate_dashboard

ENGINES = ('firebird', 'postgresql', 'mysql', 'mariadb', 'duckdb', 'sqlite')
RECORD = json.loads((Path(__file__).parent / 'fixtures/monitoring_dashboards/browser_output.json').read_text(encoding='utf-8'))
FILE = 'dashboard.sbnd'
NATIVE = {'state': 'collecting', 'sample_age_seconds': 1, 'stale_after_seconds': 15, 'samples': [{
    'scope': 'server', 'status': 'available', 'coverage': 'all', 'groups': {'version': {'status': 'available', 'values': 'LI-V5'}}}]}


def workspace(text, view='dashboard'):
    return {'format': 'ddn-source-workspace@1', 'entry': FILE, 'view': view, 'files': {FILE: text}}


@pytest.mark.parametrize('case', RECORD['cases'], ids=lambda case: f"{case['engine']}-{case['scope']}-{case['snapshot']}")
def test_the_host_writes_what_the_browser_wrote(case):
    data = RECORD['snapshots'][case['snapshot']]
    if case['engine'] == 'native':
        made = files(postgresql.native(data, case['scope'], case['source'], case['page']), 'Native PostgreSQL statistics', postgresql.NATIVE)
    else:
        made = standard(case['engine'], case['scope'], data, case.get('title'))['files']
    assert hashlib.sha256(made[FILE].encode()).hexdigest() == case['sha256']


@pytest.mark.parametrize('engine', ENGINES)
@pytest.mark.parametrize('scope', ['engine', 'server', 'database'])
def test_a_draft_is_publishable_and_holds_no_value(engine, scope):
    clean = draft(engine, scope, None)
    assert validate_dashboard(clean, scope, engine) == clean
    shown = bind(clean, scope, engine, None)
    assert shown['files'] == standard(engine, scope, None)['files'] and shown['pages'][0] == 'dashboard'
    with pytest.raises(ProjectAssetError):
        validate_dashboard(clean, 'server' if scope == 'engine' else 'engine', engine)


def test_a_published_layout_keeps_its_own_lines_and_shows_the_current_values():
    clean = draft('firebird', 'server', NATIVE)
    assert 'LI-V5' not in clean['files'][FILE]
    clean['files'][FILE] = '// my note\n' + clean['files'][FILE].replace('title "Service manager"', 'title "Mine"')
    shown = bind(clean, 'server', 'firebird', NATIVE)['files'][FILE]
    assert 'item "LI-V5"' in shown and '// my note' in shown and 'title "Mine"' in shown
    gone = bind(clean, 'server', 'firebird', {**NATIVE, 'sample_age_seconds': 99})['files'][FILE]
    assert 'LI-V5' not in gone


def test_a_very_large_inventory_shows_fewer_servers():
    fleet = {'registered_endpoints': 20, 'servers': [{'server_id': n + 1, 'name': 'x' * 9000 + str(n), 'databases': []} for n in range(20)]}
    made = standard('sqlite', 'engine', fleet)
    assert not too_large(made['files']) and 'endpoint_1"' in made['files'][FILE] and 'endpoint_20"' not in made['files'][FILE]


def test_rows_need_names_of_their_own():
    for rows in ([bound('Bad', 1)], [bound('a', 1), bound('a', 2)], [bound('a\n', 1)]):
        with pytest.raises(ValueError):
            observations([panel('p', 'P', rows)])
    assert files([panel('p', 'P', [('a', True), ('b', 15.0), ('c', 1e16)])], 'T', 'm')[FILE].count('item "15"') == 1


STANDARD = draft('firebird', 'server', None)['files'][FILE]
EXTRA = '\nview "extra" as "table.records@1"\n    with\n        id "extra"\n        title "T"\n%s'
RECORDS = '        projection\n            options\n                records\n                    item\n                        id "%s"\n'


def changed(old, new, count=1):
    assert old in STANDARD
    return STANDARD.replace(old, new, count)


# The former validator accepted exactly these of the same changes (checked side by side before it was removed).
ACCEPTED = {
    'comment': STANDARD + '\n// a note\n', 'lines': STANDARD.replace('\n', '\r\n'), 'no version': changed('version sbnd_v1.00\n', ''),
    'view': STANDARD + EXTRA % (RECORDS % 'observations'), 'use': STANDARD + EXTRA % '    use "observations" named "a"\n',
    'short view': STANDARD + '\nview extra as table.records@1\n', 'columns': changed('columns 2', 'columns 3'),
    'panel moved': changed('row 0\n                            column 0', 'row 7\n                            column 0\n                            colspan 2')}
REFUSED = {
    'binding': changed('"server_0"', '"query_0"'), 'twice': changed('"server_1"', '"server_0"'), 'not SBN': 'not SBN', 'nothing': '',
    'source': STANDARD + '\nsource "evil" as "host"\n    with\n        channel "foreign"\n', 'mode': changed('as "host"', 'as "file"'),
    'channel': changed('scratchrobin.firebird.monitoring.observations', 'scratchrobin.mysql.monitoring.observations'),
    'update': changed('update "keyed"', 'update "append"'), 'path': changed('update "keyed"\n', 'update "keyed"\n        path "/etc/passwd"\n'),
    'column': changed('id "rate"\n                type', 'id "rate2"\n                type'), 'number': changed('item "Unavailable"', 'item 5'),
    'key': changed('key "id"', 'key "panel"'), 'data': STANDARD + '\ndata "more"\n    with\n        rows empty list\n',
    **{kind: STANDARD + f'\n{kind} "a" as "record"\n    with\n        id "a"\n' for kind in ('element', 'relation', 'workarea', 'selection', 'bind')},
    'include': STANDARD + '\ninclude "other.sbnd"\n', 'notes': STANDARD + '\nnotes "x.sbnn"\n', 'asset': STANDARD + '\nasset "a"\n',
    'records': STANDARD + EXTRA % (RECORDS % 'nothing'), 'shown': STANDARD + EXTRA % '    use "nothing" named "a"\n',
    'metadata': STANDARD + EXTRA % '        metadata\n            x_record\n                a "b"\n',
    'option': STANDARD + EXTRA % '        projection\n            options\n                bogus "x"\n',
    'type': STANDARD + (EXTRA % '').replace('table.records@1', 'no.such@1'), 'same name': STANDARD + 2 * (EXTRA % ''),
    'no panel': STANDARD.replace('                            id "server"\n', '                            id "nothing"\n'),
    'page in page': STANDARD.replace('                            id "server"\n', '                            id "dashboard"\n'),
    'overlap': changed('row 0\n                            column 1', 'row 0\n                            column 0'),
    'outside': changed('column 1\n', 'column 7\n'), 'no columns': changed('columns 2', 'columns 0'), 'operator': changed('op "eq"', 'op "ne"'),
    'twice said': changed('update "keyed"\n', 'update "keyed"\n        update "keyed"\n'), 'quote': STANDARD + (EXTRA % '').replace('"T"', '"T'),
    'indent': changed('        update "keyed"', '         update "keyed"'), 'version': changed('sbnd_v1.00', 'sbnd_v9.00')}


@pytest.mark.parametrize('name', ACCEPTED)
def test_what_a_layout_may_say(name):
    clean = validate_dashboard(workspace(ACCEPTED[name]), 'server')
    assert validate_dashboard(clean, 'server') == clean


@pytest.mark.parametrize('name', REFUSED)
def test_what_a_layout_may_not_say(name):
    with pytest.raises(ProjectAssetError):
        validate_dashboard(workspace(REFUSED[name]), 'server')


def test_the_workspace_is_one_file_with_an_existing_view():
    good = workspace(STANDARD)
    for bad in ({**good, 'view': 'absent'}, {**good, 'extra': 1}, {**good, 'files': {FILE: STANDARD, 'b.sbnd': ''}}, {**good, 'format': 'other'},
                workspace(STANDARD + '// ' + 'x' * 512 * 1024), None):
        with pytest.raises(ProjectAssetError):
            validate_dashboard(bad, 'server')


def test_three_quotes_at_the_end_of_a_name_open_no_long_text():
    source = Source('data "d"\n    with\n        title "a ""b"""\nview "v" as "table.records@1"\n')
    assert source.end(0) == 3 and source.declaration('view', 'v') == 3


class Host:
    """A collector with the same three questions the real ones answer."""

    def __init__(self, data=NATIVE, refuse=()):
        self.data, self.refuse, self.asked = data, refuse, []

    def _ask(self, name, *where):
        self.asked.append((name, *where))
        if name in self.refuse:
            raise self.refuse[name]
        return self.data

    def fleet(self, owner):
        return self._ask('fleet', owner)

    def snapshot(self, owner, sid, target):
        return self._ask('snapshot', owner, sid, target)

    def definition_scope(self, owner, sid, target):
        self._ask('scope', owner, sid, target)
        return {'kind': 'engine' if sid is None else 'server' if target is None else 'database', 'owner': owner, 'sid': sid, 'target': target}


@pytest.fixture
def ask(monkeypatch):
    """The dashboard address of one engine, signed in as person 1."""
    from pgadmin.cdeadmin.workspace import assets
    from tools.tests.test_cdeadmin_project_assets import MemoryRepository
    monkeypatch.setattr(dashboard_host, 'pga_login_required', lambda view: view)
    monkeypatch.setattr(dashboard_host, 'current_user', NS(id=1))
    monkeypatch.setattr(dashboard_host, 'gettext', lambda text: text)
    store = assets.ProjectAssetService(MemoryRepository())
    monkeypatch.setattr(assets, 'service_for_app', lambda app: store)

    def client(host, engine='firebird'):
        app = flask.Flask(__name__)
        dashboard_host.add_dashboard_route(app, app, host, engine)
        browser = app.test_client()

        def read(query=''):
            answer = browser.get(f'/cdeadmin/api/monitoring/{engine}/dashboard{query}')
            assert answer.headers['Cache-Control'] == 'no-store'
            return answer.status_code, answer.get_json()
        read.definitions = dashboard_host.definitions(app, host, engine)
        return read
    return client


def test_one_answer_has_the_measured_data_and_the_ready_dashboard(ask):
    read = ask(Host())
    status, answer = read('?sid=7')
    assert status == 200 and answer['data']['observation'] == NATIVE
    shown = answer['data']['dashboard']
    assert shown['version'] == 0 and shown['pages'] == ['dashboard'] and 'LI-V5' in shown['files'][FILE]
    assert 'title "Firebird server dashboard"' in shown['files'][FILE]


def test_a_published_layout_is_filled_in_and_a_damaged_one_shows_nothing(ask):
    read = ask(Host())
    start = read.definitions.read(1, 7)
    request = {'schema': 'cdeadmin.ddn-asset.v1', 'assetRef': start['assetRef'], 'snapshot': read('?sid=7&draft=1')[1]['data']['dashboard']}
    assert 'LI-V5' not in json.dumps(request)
    request['snapshot']['files'][FILE] = request['snapshot']['files'][FILE].replace('title "Service manager"', 'title "Mine"')
    saved = read.definitions.save(1, 7, None, request)
    assert dashboard_host.with_problem(saved, 'firebird')['problem'] == ''
    read.definitions.publish(1, 7, None, {'source_version': 1, 'expected_version': 0})
    shown = read('?sid=7')[1]['data']['dashboard']
    assert shown['version'] == 1 and 'title "Mine"' in shown['files'][FILE] and 'LI-V5' in shown['files'][FILE]
    assert read('?sid=8')[1]['data']['dashboard']['version'] == 0
    published = read.definitions._publication(1, saved['assetRef'])
    read.definitions.assets.save_asset(1, (), published['assetRef']['projectId'], published['assetRef']['assetId'], {
        'schema': 'cdeadmin.ddn-asset.v1', 'assetRef': published['assetRef'], 'snapshot': workspace('not SBN')})
    status, answer = read('?sid=7')
    assert status == 400 and 'data' not in answer


def test_an_unfinished_draft_is_saved_with_the_reason_it_cannot_be_published():
    saved = {'snapshot': workspace(REFUSED['binding']), 'scope': {'kind': 'server'}}
    assert 'binding' in dashboard_host.with_problem(saved, 'firebird')['problem']


@pytest.mark.parametrize('refuse,status', [
    ({'snapshot': PermissionError('private detail')}, 403), ({'scope': PermissionError('private detail')}, 403),
    ({'snapshot': RuntimeError('private detail')}, 503), ({'scope': RuntimeError('private detail')}, 503)])
@pytest.mark.parametrize('query', ['?sid=7&target_id=db', '?sid=7&target_id=db&draft=1'])
def test_either_refusal_sends_nothing(ask, refuse, status, query):
    answered, body = ask(Host(refuse=refuse))(query)
    assert answered == status and set(body) == {'success', 'errormsg'} and 'private' not in body['errormsg']


@pytest.mark.parametrize('query', ['?target_id=db', '?sid=x', '?sid=7&target_id=', '?sid=7&target_id=' + 'x' * 256])
def test_an_unclear_target_reads_nothing(ask, query):
    host = Host()
    assert ask(host)(query)[0] == 400 and host.asked == []


def test_the_native_statistics_come_with_their_choices(ask):
    source = {'status': 'available', 'columns': [{'name': 'n', 'value_type': 'int8'}], 'rows': [[n] for n in range(23)]}
    data = {**NATIVE, 'samples': [{'scope': 'server', 'status': 'available', 'transaction_completed': True, 'groups': {'native_metrics': {
        'schema': 'postgresql-native-metric-families@1', 'sources': {'pg_a': source, 'pg_b': {'status': 'denied'}}}}}]}
    native = ask(Host(data), 'postgresql')('?sid=7&family=&page=2')[1]['data']['native']
    assert (native['families'], native['family'], native['family_page'], native['family_pages']) == (['pg_a', 'pg_b'], 'pg_a', 2, 3)
    assert 'row 21' in native['files'][FILE] and 'row 20' not in native['files'][FILE]


def test_a_layout_published_under_the_former_names_still_opens():
    old = draft('firebird', 'server', NATIVE)
    text = old['files'][FILE].replace('version sbnd_v1.00', 'version ddn-next-1')
    assert 'ddn-next-1' in text
    shown = bind({**old, 'entry': 'dashboard.ddn', 'files': {'dashboard.ddn': text}}, 'server', 'firebird', NATIVE)
    assert shown['entry'] == FILE and 'item "LI-V5"' in shown['files'][FILE]


def test_every_engine_has_the_addresses_the_browser_asks_for_and_a_stranger_gets_nothing(tmp_path):
    from unittest.mock import Mock
    from flask_login import LoginManager
    from pgadmin.cdeadmin.workspace import monitoring_host
    app = flask.Flask(__name__)
    app.config.update(SECRET_KEY='only for this test', CDEADMIN_MONITORING_LOCK_PATH=str(tmp_path / 'lock'))
    LoginManager(app).user_loader(lambda name: None)
    shared = monitoring_host.init_app(app, Mock())
    try:
        allowed = {rule.rule: rule.methods for rule in app.url_map.iter_rules()}
        browser = app.test_client()
        for engine in ENGINES:
            address = f'/cdeadmin/api/monitoring/{engine}'
            assert 'GET' in allowed[f'{address}/dashboard'] and allowed[f'{address}/definition'] >= {'GET', 'PUT', 'POST'}
            assert browser.get(f'{address}/dashboard?sid=7').status_code in (302, 401)
        assert '/cdeadmin/api/monitoring/postgresql/sources' in allowed
    finally:
        shared.close()
