"""The column types DDL would write for a MariaDB result, derived from the connector's description, match the server's own column types.

``mariadb_values.ddl_type`` is the fallback for a script when the catalog's own definition is unavailable (a result column has only the description). The
oracle is ``information_schema.COLUMNS.COLUMN_TYPE`` of the table the result was read from. Integer display widths are not in a description, so they
are dropped from both sides; ENUM and SET values and the native UUID and INET6 types are not recoverable and are tested on their own.
"""
import re
import socket
from types import SimpleNamespace

import pytest

mariadb = pytest.importorskip('mariadb', reason='the mariadb connector is not installed: not run')

from pgadmin.cdeadmin.providers.mysql_family import mariadb_values  # noqa: E402

LIVE = {'host': '127.0.0.1', 'port': 56002, 'user': 'root', 'password': ''}   # sr-live-mariadb (the project's disposable live environment)
DATABASE = 'cdeadmin_ddl_types_test'
COLUMNS = '''
    c_tiny TINYINT, c_short SMALLINT UNSIGNED, c_medium MEDIUMINT, c_int INT, c_big BIGINT UNSIGNED, c_dec DECIMAL(10,2), c_decu DECIMAL(8,3) UNSIGNED,
    c_dec0 DECIMAL(12,0), c_float FLOAT, c_double DOUBLE, c_bit BIT(5), c_date DATE, c_time TIME, c_time3 TIME(3), c_dt DATETIME, c_dt6 DATETIME(6),
    c_ts TIMESTAMP NULL, c_ts3 TIMESTAMP(3) NULL, c_year YEAR, c_char CHAR(8), c_varchar VARCHAR(20), c_latin VARCHAR(10) CHARACTER SET latin1,
    c_tinytext TINYTEXT, c_text TEXT, c_medtext MEDIUMTEXT, c_longtext LONGTEXT, c_binary BINARY(4), c_varbinary VARBINARY(9), c_tinyblob TINYBLOB,
    c_blob BLOB, c_medblob MEDIUMBLOB, c_longblob LONGBLOB, c_geometry GEOMETRY, c_json JSON'''


def normal(column_type):
    return re.sub(r'\b(tinyint|smallint|mediumint|int|bigint|year)\(\d+\)', r'\1', column_type.strip().lower())


@pytest.fixture(scope='module')
def described():
    try:
        socket.create_connection((LIVE['host'], LIVE['port']), timeout=2).close()
    except OSError:
        pytest.skip('sr-live-mariadb is not running: not run')
    connection = mariadb.connect(autocommit=True, **LIVE)
    try:
        cursor = connection.cursor()
        cursor.execute('CREATE DATABASE IF NOT EXISTS ' + DATABASE)
        cursor.execute('CREATE TABLE %s.t(%s)' % (DATABASE, COLUMNS))
        cursor.execute('SELECT column_name, column_type FROM information_schema.COLUMNS WHERE table_schema=? AND table_name=?', (DATABASE, 't'))
        server = {name: normal(kind) for name, kind in cursor.fetchall()}
        cursor.execute('SELECT * FROM %s.t' % DATABASE)
        columns = {c['name']: c for c in mariadb_values.columns(cursor)}
        cursor.execute('DROP DATABASE ' + DATABASE)
        yield server, columns
    finally:
        try:
            connection.cursor().execute('DROP DATABASE IF EXISTS ' + DATABASE)
        finally:
            connection.close()


def test_every_derivable_type_matches_the_servers_own(described):
    server, columns = described
    derived = {name: normal(column['ddl_type'] or '') for name, column in columns.items()}
    # the connector reports a JSON column as JSON, which MariaDB stores as (and accepts in DDL as an alias of) LONGTEXT
    assert derived.pop('c_json') == 'json' and server.pop('c_json') == 'longtext'
    assert derived == server


def test_enum_and_set_are_text_with_a_comment_not_a_made_up_list():
    def column(flags):
        return mariadb_values.ddl_type('STRING', display_size=1, internal_size=4, precision=0, scale=0, decimals=0, flags=flags, charset=224)
    assert column(256).startswith('TEXT /* ENUM') and column(2048).startswith('TEXT /* SET')


def test_a_type_the_description_cannot_tell_is_none():
    assert mariadb_values.ddl_type('NULL', display_size=0, internal_size=0, precision=0, scale=0, decimals=0, flags=0, charset=63) is None


def test_the_generated_script_writes_the_derived_type():
    from pgadmin.cdeadmin.workspace.sql_surface_host import generate_universal_object_sql

    class Service:
        def inspect_resource(self, server, request):
            return {'resource_id': request['resource_id'], 'resource_kind': 'table', 'display_name': 'places',
                    'extensions': {'provider': {'native': {'definition': None, 'definition_available': False}}}}

        def read_visual_admin_rows(self, server, request):
            return {'columns': [{'name': 'id', 'native_type': 'LONGLONG', 'ddl_type': 'BIGINT UNSIGNED', 'nullable': False},
                                {'name': 'label', 'native_type': 'VAR_STRING', 'ddl_type': 'VARCHAR(20)'}]}

    script = generate_universal_object_sql(
        Service(), SimpleNamespace(id=1, user_id=1), engine_id='mariadb', database_target_id='db',
        target_resource={'resource_id': 'table:db:places', 'resource_kind': 'table', 'display_name': 'places', 'display_path': ['db', 'places']},
        script_kind='ddl_create')['sql']
    assert 'BIGINT UNSIGNED' in script and 'VARCHAR(20)' in script and 'LONGLONG' not in script and 'VAR_STRING' not in script


def test_a_description_without_sizes_gives_no_type_not_an_error():
    assert mariadb_values.ddl_type('VAR_STRING', display_size=None, internal_size=None, precision=None, scale=None, decimals=None, flags=0, charset=224) is None
