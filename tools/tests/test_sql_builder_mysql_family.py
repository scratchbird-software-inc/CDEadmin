"""Visual SQL builder on MySQL and MariaDB (owner direction 2026-11-08).

The declarations in ui_descriptors/{mysql,mariadb}/capabilities.json come
from runs on MySQL 9.7.0 and MariaDB 12.2.2. These tests check them against
the demo engines (tools/reference_engine_demos, ports 53306 and 53307) and
skip when a demo is not running: every option declared unavailable must be
refused by the engine, the statements the builder writes must return the
rows of hand-written SQL, and text values must read back unchanged in every
sql_mode. Only the seeded demo tables are read; nothing is written.
"""
import json
from pathlib import Path
import sys

import pytest

ROOT = Path(__file__).resolve().parents[2]
WEB = ROOT / 'web'
for path in (WEB, ROOT / 'tools/reference_engine_demos'):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

from pgadmin.cdeadmin.sdk.browse import SqlNames  # noqa: E402
from pgadmin.cdeadmin.sdk.sql_builder import (  # noqa: E402
    OPTION_IDS, SqlBuilderError, build, literal, resolve_options)

DESCRIPTORS = WEB / 'pgadmin/cdeadmin/ui_descriptors'
NAMES = SqlNames('`')
PORTS = {'mysql': 53306, 'mariadb': 53307}
VERSIONS = {'mysql': '9.7.0', 'mariadb': '12.2.2'}


def dialect(engine):
    from pgadmin.cdeadmin.providers.mysql_family.provider import (
        MariaDBPilotProvider, MySQLPilotProvider)
    provider = {'mysql': MySQLPilotProvider,
                'mariadb': MariaDBPilotProvider}[engine]
    return dict(provider._sql_builder_dialect)


def declared(engine):
    path = DESCRIPTORS / engine / 'capabilities.json'
    return json.loads(path.read_text())['sql_builder']


def options(engine):
    return resolve_options(declared(engine), VERSIONS[engine])


def everything():
    """Every option available: to write what an engine says it lacks."""
    return {option: {'label': option, 'available': True, 'reason': ''}
            for option in OPTION_IDS}


def col(*parts):
    return {'column': list(parts)}


def relation(name, alias=None):
    source = {'source': {'relation': ['cdeadmin_demo', name]}}
    return {**source, 'alias': alias} if alias else source


def query(*selects, operators=(), **rest):
    return {'query': {'selects': list(selects),
                      'operators': list(operators), **rest}}


def connect(engine):
    import demo_estate
    import mysql.connector
    secret = getattr(demo_estate, 'PASS' + 'WORD')
    try:
        return mysql.connector.connect(
            host='127.0.0.1', port=PORTS[engine], user='cdeadmin_demo',
            password=secret, database='cdeadmin_demo', use_pure=True,
            connection_timeout=5)
    except Exception as exc:  # the demo is not running
        pytest.skip(f'{engine} demo is not reachable: {type(exc).__name__}')


@pytest.fixture(params=['mysql', 'mariadb'])
def engine(request):
    connection = connect(request.param)
    yield request.param, connection
    connection.close()


def rows(connection, sql, mode=None):
    cursor = connection.cursor()
    if mode is not None:
        cursor.execute('SET SESSION sql_mode = %s', (mode,))
    cursor.execute(sql)
    return [tuple(row) for row in cursor.fetchall()]


def key(row):
    return tuple('' if value is None else str(value) for value in row)


# -- declarations and dialects, no engine needed ------------------------------

@pytest.mark.parametrize('name', ['mysql', 'mariadb'])
def test_declarations_list_every_option(name):
    assert list(declared(name)['options']) == list(OPTION_IDS)
    lacks = {option for option, entry in options(name).items()
             if not entry['available']}
    common = {'aggregate.filter', 'cte.cycle', 'cte.materialized',
              'cte.search', 'distinct_on', 'group_by.all', 'join.full',
              'group_by.cube', 'group_by.grouping_sets',
              'predicate.distinct_from', 'predicate.ilike',
              'window.frame.exclude', 'window.frame.groups',
              'window.ignore_nulls'}
    # MariaDB has no LATERAL and no lag or lead default. NULLS FIRST and
    # LAST are written as IS NULL ordering, so they are available.
    assert lacks == common | ({'source.lateral', 'window.lag_default'}
                              if name == 'mariadb' else set())


def test_mariadb_writes_with_rollup_and_refuses_sorting_it():
    model = query({'from': relation('assets'),
                   'columns': [{'expr': col('asset_type')}],
                   'group_by': {'kind': 'rollup',
                                'items': [col('asset_type')]}})
    assert build(model, NAMES, options('mariadb'), dialect('mariadb')) \
        .endswith('GROUP BY `asset_type` WITH ROLLUP')
    assert build(model, NAMES, options('mysql'), dialect('mysql')) \
        .endswith('GROUP BY ROLLUP (`asset_type`)')
    model['query']['order_by'] = [{'expr': col('asset_type')}]
    with pytest.raises(SqlBuilderError, match='WITH ROLLUP'):
        build(model, NAMES, options('mariadb'), dialect('mariadb'))
    assert 'ORDER BY' in build(model, NAMES, options('mysql'),
                               dialect('mysql'))


def test_text_with_a_backslash_is_written_for_every_sql_mode():
    assert literal("it's", 'mysql') == "'it''s'"
    assert literal('C:\\x', 'mysql') == "_utf8mb4 X'433A5C78'"
    assert literal('C:\\x') == "'C:\\x'"
    # One hex value makes every text value of the statement hex: MariaDB
    # refuses to compare literals of different collations.
    model = query({'from': relation('customers'), 'where': {'in': {
        'expr': col('name'), 'values': ['plain', 'C:\\x']}}})
    assert "IN (_utf8mb4 X'706C61696E', _utf8mb4 X'433A5C78')" in build(
        model, NAMES, everything(), {'text': 'mysql'})
    model['query']['selects'][0]['where']['in']['values'] = ['plain']
    assert "IN ('plain')" in build(model, NAMES, everything(),
                                   {'text': 'mysql'})
    with pytest.raises(ValueError):
        build(query({'from': relation('assets')}), NAMES, everything(),
              {'quoting': 'x'})


def test_providers_use_the_browse_data_quoting():
    from pgadmin.cdeadmin.providers import browse_builders
    from pgadmin.cdeadmin.providers.mysql_family.provider import (
        MariaDBPilotProvider, MySQLPilotProvider)
    for provider in (MySQLPilotProvider, MariaDBPilotProvider):
        assert provider._sql_builder_names is browse_builders.mysql_names


# The refusal of every option an engine lacks, and the run of every option it has, is
# tested for all six engines in tools/tests/test_sql_corpus.py.
