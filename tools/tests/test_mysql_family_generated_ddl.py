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
