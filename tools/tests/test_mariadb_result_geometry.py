"""A MariaDB result column of a spatial type reaches the SQL Editor named, so its Geometry action is offered.

The editor offers Show Geometry only when a result column's native type is one the language profile declares (``result_geometry.native_types`` in
``language_profiles.json``, the check ``isGeometryColumn`` in ``resultGeometry.js``). MySQL names its columns through ``mysql_values.columns``; MariaDB's
driver reports only a numeric type code (GEOMETRY is 255), so ``mariadb_values.columns`` names it from the connector's field types.
"""
import json
import socket
from pathlib import Path
from types import SimpleNamespace

import pytest

mariadb = pytest.importorskip('mariadb', reason='the mariadb connector is not installed: not run')

from pgadmin.cdeadmin.providers.mysql_family import mariadb_values  # noqa: E402

PROFILES = Path(mariadb_values.__file__).resolve().parents[2] / 'ui_descriptors' / 'language_profiles.json'
LIVE = {'host': '127.0.0.1', 'port': 56002, 'user': 'root', 'password': ''}   # sr-live-mariadb (the project's disposable live environment)


def declared():
    profile = json.loads(PROFILES.read_text(encoding='utf-8'))
    profiles = profile.get('profiles', profile)
    return [str(name).lower() for name in profiles['mariadb-sql']['result_geometry']['native_types']]


def columns_of(description):
    """The columns the MariaDB client hands the editor for a cursor with this description (the connector's cursor also carries ``metadata``)."""
    return mariadb_values.columns(SimpleNamespace(description=description, metadata={}))


def is_geometry(column):
    """``isGeometryColumn`` in resultGeometry.js."""
    native = str(column.get('native_type') or column.get('data_type') or column.get('engine_type') or '').lower().split('(')[0].strip()
    return native in declared()


def test_the_profile_declares_the_mariadb_spatial_types():
    assert {'geometry', 'point', 'polygon'} <= set(declared())


def test_a_geometry_column_from_the_driver_is_named_so_the_profile_recognises_it():
    [column] = columns_of([('g', 255, None, None, None, None, True, 0)])
    assert column['native_type'] != '255', 'the numeric driver code was passed on: no declared type name matches it'
    assert is_geometry(column)


def test_an_ordinary_column_is_not_taken_for_geometry():
    columns = columns_of([('n', 3, None, None, None, None, False, 0), ('t', 253, None, None, None, None, True, 0)])
    assert [is_geometry(c) for c in columns] == [False, False]


def test_the_live_server_reports_geometry_as_the_code_the_client_names():
    try:
        socket.create_connection((LIVE['host'], LIVE['port']), timeout=2).close()
    except OSError:
        pytest.skip('sr-live-mariadb is not running: not run')
    connection = mariadb.connect(**LIVE)
    try:
        cursor = connection.cursor()
        cursor.execute("SELECT ST_GeomFromText('POINT(1 2)') AS g, 1 AS n")
        description = cursor.description
    finally:
        connection.close()
    assert description[0][1] == mariadb.constants.FIELD_TYPE.GEOMETRY == 255
    geometry, number = columns_of(description)
    assert is_geometry(geometry) and not is_geometry(number)


def test_the_browse_data_grid_names_a_geometry_column_on_the_live_server():
    """Browse data reads rows through ``RelationalAdministration.read_rows``, which had its own ``str(type_code)``; the grid's columns carry the name too."""
    try:
        socket.create_connection((LIVE['host'], LIVE['port']), timeout=2).close()
    except OSError:
        pytest.skip('sr-live-mariadb is not running: not run')
    from pgadmin.cdeadmin.providers.mysql_family import provider
    client = provider._create_client(provider.MARIADB_PROFILE, SimpleNamespace(), SimpleNamespace(pool_namespace='result-geometry-grid-test'))
    connection = mariadb.connect(autocommit=True, **LIVE)
    database = 'cdeadmin_geo_grid_test'
    try:
        cursor = connection.cursor()
        cursor.execute('CREATE DATABASE IF NOT EXISTS ' + database)
        cursor.execute('CREATE TABLE %s.places(id INT PRIMARY KEY, shape GEOMETRY, label VARCHAR(20))' % database)
        cursor.execute("INSERT INTO %s.places VALUES (1, ST_GeomFromText('POINT(1 2)'), 'a')" % database)
        page = provider.MARIADB_ADMINISTRATION.read_rows(client, {
            '_provider_route': {'route_id': 'grid-geometry-test', 'host': LIVE['host']},
            'target_resource': {'resource_id': 'table:%s:places' % database, 'resource_kind': 'table', 'display_name': 'places',
                                'display_path': [database, 'places']},
            'limit': 10,
        }, connection=connection)
        cursor.execute('DROP DATABASE ' + database)
    finally:
        try:
            connection.cursor().execute('DROP DATABASE IF EXISTS ' + database)
        finally:
            connection.close()
    columns = {c['name']: c for c in page['columns']}
    assert is_geometry(columns['shape']) and not is_geometry(columns['id']) and not is_geometry(columns['label'])
    assert [columns[name].get('ddl_type') for name in ('id', 'shape', 'label')] == ['INT', 'GEOMETRY', 'VARCHAR(20)']   # the type a script would write
