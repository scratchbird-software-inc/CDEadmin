"""Owned SQL notebook qualification for SQLite, DuckDB, MariaDB, PostgreSQL and Firebird.

Runs the real application: authenticated asset save/open/revisions, explicit
execution in a native session, exact typed values, redacted bounded snapshots,
portable export/import, credential refusal, and a pending native transaction
that notebook storage and sharing must not commit.
MariaDB, PostgreSQL and network Firebird run in owned Docker containers; embedded
Firebird, SQLite and DuckDB run in process. The MySQL run is separate
(`cdeadmin_mysql_notebook_qualification.py`).
"""
import argparse
import builtins
import contextlib
import os
import secrets
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import time
import uuid

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / 'web'), str(ROOT / 'tools')]
MODEL = 'web/pgadmin/static/js/cdeadmin_ui/projects/SQLNotebookModel.js'
# engine -> (registration profile, language profile, id column type, id literal, expected display string)
ENGINES = {
    'sqlite': ('sqlite-native', 'sqlite-sql', 'INTEGER', '9223372036854775807', '9223372036854775807'),
    'duckdb': ('duckdb-native', 'duckdb-sql', 'HUGEINT', '170141183460469231731687303715884105727',
               '170141183460469231731687303715884105727'),
    'mariadb': ('mariadb-native', 'mariadb-sql', 'BIGINT UNSIGNED', '18446744073709551615', '18446744073709551615'),
    'postgresql': ('postgresql-native', 'postgresql-sql', 'NUMERIC(30,0)', '123456789012345678901234567890',
                   '123456789012345678901234567890'),
    'firebird': ('firebird-native', 'firebird-sql', 'INT128', '170141183460469231731687303715884105727',
                 '170141183460469231731687303715884105727'),
    'firebird-embedded': ('firebird-embedded', 'firebird-sql', 'INT128', '170141183460469231731687303715884105727',
                          '170141183460469231731687303715884105727'),
}
# Scope engine id, extension key of the native payload, and how the session holds a transaction.
SCOPE_ENGINE = {'firebird-embedded': 'firebird'}


def model(operation, value):
    script = """import {readFileSync} from 'node:fs';
const m=await import('data:text/javascript;base64,'+readFileSync(process.argv[1]).toString('base64'));
const v=JSON.parse(readFileSync(0,'utf8'));
const result=process.argv[2]==='snapshot' ? m.retainedSnapshot(v.rendered,v.source,v.scope,v.policies) : m.portableNotebook(v);
process.stdout.write(JSON.stringify(result));"""
    result = subprocess.run(['node', '--input-type=module', '-e', script, str(ROOT / MODEL), operation],
        input=json.dumps(value), text=True, capture_output=True, check=True)
    return json.loads(result.stdout)


class Fixture:
    """What one engine contributes: a running database, its route and an independent observer."""
    route = {}; host = None; port = 1; username = ''; database = ''; password = None; version = ''
    def count(self):
        raise NotImplementedError
    def begin(self, post, session_id, execute):
        """Open a pending native transaction in the session."""
        raise NotImplementedError


def _insert_sql(id_type, literal):
    return ('CREATE TABLE evidence(id %s, note VARCHAR(80), token VARCHAR(80))' % id_type,
            "INSERT INTO evidence VALUES(%s, 'native 雪', 'private-value')" % literal,
            'CREATE TABLE effects(id INTEGER)')


@contextlib.contextmanager
def file_fixture(engine, output, id_type, literal):
    fixture = Fixture()
    fixture.database = str(output / ('primary.sqlite' if engine == 'sqlite' else 'primary.duckdb'))
    fixture.route = {'database': fixture.database, 'filesystem_root': str(output)}
    fixture.host, fixture.username = None, ''
    if engine == 'sqlite':
        import sqlite3
        fixture.version = sqlite3.sqlite_version
        opener = lambda: sqlite3.connect(fixture.database)
    else:
        import duckdb
        fixture.version = duckdb.__version__
        setup = duckdb.connect(fixture.database)
        opener = lambda: setup
    setup = opener()
    for statement in _insert_sql(id_type, literal):
        setup.execute(statement)
    setup.commit() if engine == 'sqlite' else None
    observer = opener() if engine == 'sqlite' else setup
    fixture.count = lambda: observer.execute('SELECT COUNT(*) FROM effects').fetchone()[0]
    def begin(post, session_id, execute):
        if engine == 'sqlite':  # DuckDB sessions already hold an open transaction
            execute('BEGIN')
    fixture.begin = begin
    yield fixture


@contextlib.contextmanager
def mariadb_fixture(output, id_type, literal):
    from mariadb_qualification_support import server
    fixture = Fixture()
    with server(output / 'fixture') as (route, _name, owned):
        from tools.cdeadmin_mysql_family_object_live_orchestrator import _root_connection
        oracle = _root_connection('mariadb', route['port']); oracle.autocommit = True
        cursor = oracle.cursor()
        try:
            cursor.execute('SELECT VERSION()'); fixture.version = cursor.fetchone()[0]
            cursor.execute('CREATE DATABASE sr_nb'); cursor.execute('USE sr_nb')
            for statement in _insert_sql(id_type, literal):
                cursor.execute(statement)
            fixture.password = secrets.token_urlsafe(24)
            cursor.execute("CREATE USER nb_admin@'%%' IDENTIFIED BY '%s'" % fixture.password)
            cursor.execute("GRANT ALL ON *.* TO nb_admin@'%' WITH GRANT OPTION")
            fixture.host, fixture.port, fixture.username, fixture.database = route['host'], route['port'], 'nb_admin', 'sr_nb'
            fixture.route = {**route, 'database': 'sr_nb', 'user': 'nb_admin', 'autocommit': True,
                'credential_kinds': ['database_password']}
            def count():
                cursor.execute('SELECT COUNT(*) FROM effects'); return cursor.fetchone()[0]
            fixture.count = count
            def begin(post, session_id, execute):
                post('transaction_action', session_id=session_id, transaction_action='autocommit_off')
            fixture.begin = begin
            yield fixture
        finally:
            cursor.close(); oracle.close()


@contextlib.contextmanager
def postgresql_fixture(output, id_type, literal):
    import psycopg
    from postgresql_qualification_support import server
    fixture = Fixture()
    with server(output / 'fixture') as (route, password, _proof):
        with psycopg.connect(host=route['host'], port=route['port'], user=route['user'], dbname='postgres',
                password=password, autocommit=True) as connection:
            fixture.version = connection.execute('SHOW server_version').fetchone()[0]
            for statement in _insert_sql(id_type, literal):
                connection.execute(statement)
            fixture.password = password
            fixture.host, fixture.port, fixture.username, fixture.database = route['host'], route['port'], route['user'], 'postgres'
            fixture.route = dict(route)
            fixture.target = 'postgresql-database:%d' % connection.execute(
                "SELECT oid FROM pg_database WHERE datname='postgres'").fetchone()[0]
            fixture.count = lambda: connection.execute('SELECT COUNT(*) FROM effects').fetchone()[0]
            def begin(post, session_id, execute):
                execute('BEGIN')
            fixture.begin = begin
            yield fixture


@contextlib.contextmanager
def firebird_fixture(engine, output, id_type, literal):
    import firebird.driver as native
    fixture = Fixture(); container = None
    library = os.environ.get('CDEADMIN_FIREBIRD_CLIENT_LIBRARY')
    if not library:
        raise RuntimeError('Run with the Firebird runtime: eval "$(python3 tools/development/firebird_runtime.py --env)"')
    native.driver_config.fb_client_library.value = library
    try:
        if engine == 'firebird':
            password = secrets.token_urlsafe(18); name = 'sr-nb-firebird-' + secrets.token_hex(6)
            subprocess.run(['docker', 'run', '-d', '--rm', '--name', name, '-p', '127.0.0.1::3050',
                '-e', 'FIREBIRD_ROOT_PASSWORD=' + password, 'firebirdsql/firebird:5.0.4'],
                check=True, capture_output=True); container = name
            port = int(subprocess.run(['docker', 'port', name, '3050/tcp'], check=True, capture_output=True,
                text=True).stdout.strip().rsplit(':', 1)[1])
            path = '/var/lib/firebird/data/nb.fdb'
            deadline = time.monotonic() + 90
            while True:
                try:
                    connection = native.create_database('127.0.0.1/%d:%s' % (port, path), user='SYSDBA',
                        password=password, charset='UTF8'); break
                except Exception:
                    if time.monotonic() > deadline: raise
                    time.sleep(1)
            fixture.host, fixture.port, fixture.username, fixture.database, fixture.password = '127.0.0.1', port, 'SYSDBA', path, password
            fixture.route = {'host': '127.0.0.1', 'port': port, 'database': path, 'user': 'SYSDBA', 'charset': 'UTF8',
                'credential_kinds': ['database_password']}
            dsn = '127.0.0.1/%d:%s' % (port, path)
            opener = lambda: native.connect(dsn, user='SYSDBA', password=password, charset='UTF8')
        else:
            path = str(output / 'primary.fdb')
            connection = native.create_database(path, user='SYSDBA', charset='UTF8')
            fixture.database, fixture.username = path, 'SYSDBA'
            fixture.route = {'database': path, 'filesystem_root': str(output), 'user': 'SYSDBA', 'charset': 'UTF8',
                'attachment_mode': 'embedded'}
            opener = lambda: native.connect(path, user='SYSDBA', charset='UTF8')
        for statement in _insert_sql(id_type, literal):  # DDL is visible only after commit
            connection.execute_immediate(statement); connection.commit()
        connection.close()
        fixture.version = opener().info.version
        def count():
            with opener() as observer:
                cursor = observer.cursor(); cursor.execute('SELECT COUNT(*) FROM effects')
                return cursor.fetchone()[0]
        fixture.count = count
        def begin(post, session_id, execute):
            """Firebird sessions already hold an open transaction."""
        fixture.begin = begin
        yield fixture
    finally:
        if container:
            subprocess.run(['docker', 'stop', container], capture_output=True, timeout=60)


def make_fixture(engine, output, id_type, literal):
    if engine in ('sqlite', 'duckdb'):
        return file_fixture(engine, output, id_type, literal)
    if engine == 'mariadb':
        return mariadb_fixture(output, id_type, literal)
    if engine == 'postgresql':
        return postgresql_fixture(output, id_type, literal)
    return firebird_fixture(engine, output, id_type, literal)


def qualify(output, engine):
    registration_id, language, id_type, literal, expected_id = ENGINES[engine]
    scope_engine = SCOPE_ENGINE.get(engine, engine)
    output = Path(output).resolve()
    if output == ROOT or ROOT in output.parents:
        raise ValueError('Evidence belongs outside source')
    output.mkdir(parents=True, exist_ok=False, mode=0o700)
    builtins.SERVER_MODE = None
    import config
    config.SERVER_MODE = False; config.TESTING = True; config.WTF_CSRF_ENABLED = False
    config.MASTER_PASSWORD_REQUIRED = False; config.USE_OS_SECRET_STORAGE = False
    for option, value in {'DATA_DIR': 'app', 'SQLITE_PATH': 'app/application.db', 'SESSION_DB_PATH': 'app/sessions',
            'STORAGE_DIR': 'app/storage', 'LOG_FILE': 'app/application.log', 'AZURE_CREDENTIAL_CACHE_DIR': 'app/azure',
            'CDEADMIN_OPERATION_STORE_PATH': 'app/operations.json'}.items():
        setattr(config, option, str(output / value))
    from pgadmin import create_app
    from pgadmin.model import db, User, ServerGroup, Server, EndpointDatabaseTarget
    from pgadmin.cdeadmin.endpoints.profiles import registration_profile
    from pgadmin.cdeadmin.workspace.sql_notebooks import ASSET_TYPE, FORMAT
    from flask import url_for
    paths = [MODEL, 'web/pgadmin/static/js/cdeadmin_ui/projects/SQLNotebook.jsx',
        'web/pgadmin/static/js/Dialogs/ProviderWorkspaceContent.jsx',
        'web/pgadmin/cdeadmin/workspace/assets.py', 'web/pgadmin/cdeadmin/workspace/sql_notebooks.py',
        str(Path(__file__).relative_to(ROOT))]
    proof = {'complete': False, 'engine': engine, 'history_testing': 'not run',
        'source_sha256': {p: hashlib.sha256((ROOT / p).read_bytes()).hexdigest() for p in paths}}
    session_id = None
    try:
      with make_fixture(engine, output, id_type, literal) as fixture:
        proof['engine_version'] = fixture.version
        app = create_app('ScratchRobin SQL notebook ' + engine); app.PGADMIN_RUNTIME = False
        app.config['USER_CONFIG_LOGIN_REQUIRED'] = False; app.PGADMIN_INT_KEY = ''
        app.run_before_app_start(); client = app.test_client()
        with app.test_request_context('/'):
            owner = User.query.first().id
            group = ServerGroup.query.filter_by(user_id=owner).first()
            for key, preference in app.blueprints['NODE-engine_type'].connector_visibility.items():
                if key.startswith(scope_engine):
                    preference.set(True, user_id=owner)
            server = Server(user_id=owner, servergroup_id=group.id, name='Notebook ' + engine, host=fixture.host,
                port=fixture.port, username=fixture.username, maintenance_db=fixture.database or None, save_password=0)
            if engine == 'postgresql':
                # PostgreSQL keeps the inherited Connect; the provider workspace uses that connection.
                server.connection_params = {'sslmode': 'disable'}
            else:
                server._cde_endpoint_registration = registration_profile(registration_id)
                server._cde_endpoint_route_configuration = fixture.route
            db.session.add(server); db.session.commit(); target = getattr(fixture, 'target', None) or str(uuid.uuid4())
            if engine != 'postgresql':
                db.session.add(EndpointDatabaseTarget(id=target, endpoint_id=server.endpoint_profile.id,
                    display_name=Path(fixture.database).name or fixture.database, database=fixture.database,
                    configuration='{}', active=1))
                db.session.commit()
            url = url_for('NODE-server.cde_workspace_id', gid=group.id, sid=server.id)
            verify = url_for('NODE-server.connect_id' if engine == 'postgresql' else 'NODE-server.verify_endpoint_id',
                gid=group.id, sid=server.id)
            scope = {'engine': scope_engine, 'endpoint_id': str(server.endpoint_profile.id), 'database_target_id': target}
        with client.session_transaction() as login:
            login['_user_id'] = str(owner); login['_fresh'] = True
        verified = client.post(verify, json={'password': fixture.password} if fixture.password else {}).get_json()
        assert verified['success'], verified

        def post(action, **fields):
            reply = client.post(url, json={'action': action, 'database_target_id': target, **fields})
            result = reply.get_json(); assert reply.status_code == 200 and result.get('success'), result
            return result['data']

        def asset(method, path, body=None, expected=200):
            reply = client.open('/cdeadmin/api/projects/' + path, method=method, json=body)
            result = reply.get_json(); assert reply.status_code == expected, result
            if expected == 200:
                assert result['success']; return result['data']
            assert not result.get('success'); return result

        def execute(sql):
            started = post('execute', session_id=session_id, source=sql, parameters=[], history_sensitive=True)
            limit = time.monotonic() + 30
            while time.monotonic() < limit:
                reply = post('poll', occurrence_id=started['occurrence_id'], buffer_rows=100)
                if reply['occurrence']['operation']['terminal']:
                    extensions = reply['occurrence'].get('result', {}).get('extensions', {})
                    payload = next(iter(extensions.values()), {}).get('payload', {}) if extensions else {}
                    assert not payload.get('error'), payload.get('error')
                    return reply.get('rendered_result')
                time.sleep(.02)
            raise TimeoutError('Notebook statement did not finish')

        project = 'notebook-' + engine
        asset('PUT', project, {'name': project})
        source = 'SELECT id, note, token FROM evidence'
        content = {'format': FORMAT, 'scope': scope, 'cells': [
            {'id': 'note', 'kind': 'note', 'source': 'Investigation; notes are inert.'},
            {'id': 'query', 'kind': 'sql', 'source': source, 'snapshot': None},
            {'id': 'mutation', 'kind': 'sql', 'source': 'INSERT INTO effects VALUES(2)', 'snapshot': None}]}
        body = {'asset_type': ASSET_TYPE, 'schema_name': ASSET_TYPE, 'schema_version': 1, 'name': 'Investigation',
            'path': 'notebooks/investigation.json', 'content': content, 'expected_version': 0}
        assert asset('PUT', project + '/assets/investigation', body)['version'] == 1
        for _ in range(2):  # opening never executes the stored INSERT
            assert asset('GET', project + '/assets/investigation')['content'] == content
        assert model('portable', content)['scope'] is None
        assert fixture.count() == 0
        session_id = post('open_session', language_profile=language)['session_id']
        rendered = execute(source)
        snapshot = model('snapshot', {'rendered': rendered, 'source': source, 'scope': scope,
            'policies': {'0': 'retain', '1': 'retain', '2': 'redact'}})
        assert snapshot['rows'] == [[expected_id, 'native 雪', '[REDACTED]']], snapshot
        content['cells'][1]['snapshot'] = snapshot; body['expected_version'] = 1
        assert asset('PUT', project + '/assets/investigation', body)['version'] == 2
        asset('PUT', project + '/assets/investigation', body, expected=409)
        assert asset('GET', project + '/assets/investigation?version=1')['content']['cells'][1]['snapshot'] is None
        shared = model('portable', content); encoded = json.dumps(shared)
        secrets_seen = [scope['endpoint_id'], target, 'private-value', 'session_id', fixture.database]
        if fixture.password: secrets_seen.append(fixture.password)
        assert all(s not in encoded for s in secrets_seen if s)
        asset('PUT', project + '/assets/imported', {**body, 'path': 'notebooks/imported.json', 'name': 'Imported',
            'expected_version': 0, 'content': shared})
        asset('PUT', project + '/assets/rejected', {**body, 'expected_version': 0,
            'content': {**shared, 'password': 'x'}}, expected=400)
        # Storage and sharing must not commit the user's pending native work.
        fixture.begin(post, session_id, execute)
        execute('INSERT INTO effects VALUES(1)')
        asset('GET', project + '/assets/investigation'); model('portable', shared)
        asset('PUT', project + '/assets/investigation', {**body, 'expected_version': 2})
        assert fixture.count() == 0
        post('transaction_action', session_id=session_id, transaction_action='rollback')
        assert fixture.count() == 0
        post('close_session', session_id=session_id); session_id = None
        proof.update(complete=True, checks=[
            'authenticated-save-open-revisions-import-export-never-execute-stored-DML',
            'explicit-native-session-execution-exact-typed-value-and-redacted-bounded-snapshot',
            'optimistic-revision-conflict-and-prior-revision-retrievable',
            'portable-binding-session-and-value-exclusion', 'credential-document-refused',
            'pending-native-transaction-not-committed-by-storage-or-sharing'])
    finally:
        (output / 'summary.json').write_text(json.dumps(proof, indent=2) + '\n')
    return proof


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('engine', choices=sorted(ENGINES)); parser.add_argument('output')
    arguments = parser.parse_args()
    print(json.dumps(qualify(arguments.output, arguments.engine), indent=2))
