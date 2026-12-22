"""Generate SQL > CREATE for a MariaDB or MySQL table scripts the server's own definition, not one rebuilt from result-column types.

The MySQL-family catalogs keep the complete ``SHOW CREATE`` statement under ``definition`` (``definition_available`` says it was read). The script
generator looked only for ``ddl`` and ``source``, so these tables always took the fallback that writes each column's ``native_type``, which for a result
column is a connector type name such as ``LONGLONG`` and not a type the server accepts in DDL.
"""
import socket
from types import SimpleNamespace

import pytest

from pgadmin.cdeadmin.workspace.sql_surface_host import generate_universal_object_sql

CREATE = ('CREATE TABLE `places` (\n  `id` int(11) NOT NULL,\n  `shape` geometry DEFAULT NULL,\n  `label` varchar(20) DEFAULT NULL,\n'
          '  PRIMARY KEY (`id`)\n) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4')


class Service:
    """A workspace service that inspects one resource, as the provider's catalog returns it."""

    def __init__(self, native, columns=()):
        self.native, self.columns = native, list(columns)

    def inspect_resource(self, server, request):
        return {'resource_id': request['resource_id'], 'resource_kind': 'table', 'display_name': 'places',
                'extensions': {'provider': {'native': self.native}}}

    def read_visual_admin_rows(self, server, request):
        return {'columns': self.columns}


def script(engine, native, kind='ddl_create', columns=()):
    return generate_universal_object_sql(
        Service(native, columns), SimpleNamespace(id=1, user_id=1), engine_id=engine, database_target_id='db',
        target_resource={'resource_id': 'table:db:places', 'resource_kind': 'table', 'display_name': 'places', 'display_path': ['db', 'places']},
        script_kind=kind)


@pytest.mark.parametrize('engine', ['mariadb', 'mysql'])
def test_create_scripts_the_servers_own_definition(engine):
    page = [{'name': 'shape', 'native_type': 'GEOMETRY'}, {'name': 'id', 'native_type': 'LONGLONG'}]
    generated = script(engine, {'definition': CREATE, 'definition_available': True}, columns=page)
    assert generated['sql'] == CREATE


@pytest.mark.parametrize('engine', ['mariadb', 'mysql'])
def test_an_unavailable_definition_is_not_scripted(engine):
    generated = script(engine, {'definition': None, 'definition_available': False})
    assert 'LONGLONG' not in generated['sql'] and generated['sql'].startswith('CREATE TABLE')


def test_the_drop_script_is_unchanged_by_a_known_definition():
    generated = script('mariadb', {'definition': CREATE, 'definition_available': True}, kind='ddl_drop')
    assert generated['sql'].startswith('DROP TABLE')


def test_the_live_servers_definition_is_scripted():
    mariadb = pytest.importorskip('mariadb', reason='the mariadb connector is not installed: not run')
    try:
        socket.create_connection(('127.0.0.1', 56002), timeout=2).close()
    except OSError:
        pytest.skip('sr-live-mariadb is not running: not run')
    connection = mariadb.connect(host='127.0.0.1', port=56002, user='root', password='', autocommit=True)
    database = 'cdeadmin_ddl_gen_test'
    try:
        cursor = connection.cursor()
        cursor.execute('CREATE DATABASE IF NOT EXISTS ' + database)
        cursor.execute('CREATE TABLE %s.places(id INT PRIMARY KEY, shape GEOMETRY, label VARCHAR(20))' % database)
        cursor.execute('SHOW CREATE TABLE %s.places' % database)
        definition = cursor.fetchone()[1]
        cursor.execute('DROP DATABASE ' + database)
    finally:
        try:
            connection.cursor().execute('DROP DATABASE IF EXISTS ' + database)
        finally:
            connection.close()
    generated = script('mariadb', {'definition': definition, 'definition_available': True})
    assert generated['sql'] == definition and 'geometry' in definition.lower()


# ---- no definition, but the catalog's COLUMNS rows: the script writes the server's own column types

def column_row(name, position, column_type, nullable='YES', key=''):
    return {'column_name': name, 'ordinal_position': position, 'column_type': column_type, 'is_nullable': nullable, 'column_key': key}


COLUMN_ROWS = [column_row('label', 3, "enum('a','b')"), column_row('id', 1, 'int(11)', 'NO', 'PRI'), column_row('shape', 2, 'geometry')]


class NoPeekService(Service):
    def read_visual_admin_rows(self, server, request):
        raise AssertionError('the catalog has the columns: no row needs reading')


def catalog_script(engine, native):
    return generate_universal_object_sql(
        NoPeekService(native), SimpleNamespace(id=1, user_id=1), engine_id=engine, database_target_id='db',
        target_resource={'resource_id': 'table:db:places', 'resource_kind': 'table', 'display_name': 'places', 'display_path': ['db', 'places']},
        script_kind='ddl_create')['sql']


@pytest.mark.parametrize('engine', ['mariadb', 'mysql'])
def test_without_a_definition_the_catalogs_column_types_are_scripted_in_order(engine):
    sql = catalog_script(engine, {'definition': None, 'definition_available': False, 'children': {'COLUMNS': COLUMN_ROWS}})
    lines = [line.strip() for line in sql.splitlines()]
    assert lines[1:4] == ['`id` int(11) NOT NULL,', '`shape` geometry,', "`label` enum('a','b')"]


def test_a_known_definition_still_wins_over_the_columns():
    assert catalog_script('mariadb', {'definition': CREATE, 'definition_available': True, 'children': {'COLUMNS': COLUMN_ROWS}}) == CREATE


def live_catalog_columns(engine):
    """The catalog resource of a table on the live server (the project's disposable environment), its scratch database dropped afterwards."""
    import subprocess

    database = 'cdeadmin_ddl_cat_test'
    if engine == 'mariadb':
        driver, module, port, password = pytest.importorskip('mariadb'), 'mariadb_catalog', 56002, ''
    else:
        driver, module, port = pytest.importorskip('mysql.connector'), 'mysql_catalog', 56003
        env = subprocess.run(['docker', 'inspect', 'sr-live-mysql', '--format', '{{range .Config.Env}}{{println .}}{{end}}'], capture_output=True, text=True).stdout
        password = next((line.split('=', 1)[1] for line in env.splitlines() if line.startswith('MYSQL_ROOT_PASSWORD=')), '')
    try:
        socket.create_connection(('127.0.0.1', port), timeout=2).close()
    except OSError:
        pytest.skip('sr-live-%s is not running: not run' % engine)
    catalog = __import__('pgadmin.cdeadmin.providers.mysql_family.' + module, fromlist=[module])
    settings = dict(host='127.0.0.1', port=port, user='root', password=password, autocommit=True)
    admin = driver.connect(**settings)
    try:
        cursor = admin.cursor()
        cursor.execute('DROP DATABASE IF EXISTS ' + database)
        cursor.execute('CREATE DATABASE ' + database)
        cursor.execute("CREATE TABLE %s.places(id INT PRIMARY KEY, shape GEOMETRY, label ENUM('a','b'), amount DECIMAL(10,2) NOT NULL)" % database)
        reader = driver.connect(database=database, **settings)
        try:
            captured = catalog.capture(reader, database)
        finally:
            reader.close()
    finally:
        try:
            admin.cursor().execute('DROP DATABASE IF EXISTS ' + database)
        finally:
            admin.close()
    table = next(item for item in captured['resources'] if item['resource_kind'] == 'table')
    return table['native']


@pytest.mark.parametrize('engine', ['mariadb', 'mysql'])
def test_the_live_catalog_columns_script_the_servers_own_types(engine):
    native = dict(live_catalog_columns(engine), definition=None, definition_available=False)
    sql = catalog_script(engine, native)
    assert '`id` int' in sql and '`shape` geometry' in sql and "enum('a','b')" in sql and '`amount` decimal(10,2) NOT NULL' in sql
