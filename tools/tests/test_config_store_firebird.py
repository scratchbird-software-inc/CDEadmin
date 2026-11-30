"""The configuration models on Firebird through the in-tree dialect."""
import pytest
import test_cdeadmin_relational_providers  # noqa: F401

pytest.importorskip('sqlalchemy_firebird', reason='needs the sqlalchemy-firebird dialect (requirements.txt)')
from sqlalchemy import create_engine, inspect, select, text
from pgadmin.model import db
from pgadmin.cdeadmin.config_store.firebird_dialect import config_store_url


@pytest.fixture(scope='module')
def engine(tmp_path_factory):
    eng = create_engine(config_store_url(tmp_path_factory.mktemp('cfg') / 'cdeadmin.fdb'))
    db.metadata.create_all(eng)
    yield eng
    eng.dispose()


def test_every_model_table_is_created(engine):
    assert set(inspect(engine).get_table_names()) >= {t.lower() for t in db.metadata.tables}
    assert len(db.metadata.tables) >= 66


def test_json_columns_round_trip_including_large_values(engine):
    from sqlalchemy import JSON, Column, Integer, MetaData, Table
    server = db.metadata.tables['server']
    assert 'connection_params' in [c.name for c in server.columns if isinstance(c.type, JSON)]
    # a standalone table with the same column type avoids unrelated foreign keys
    probe = Table('json_probe', MetaData(), Column('id', Integer, primary_key=True), Column('doc', JSON))
    probe.create(engine)
    big = {'rows': [{'n': i, 'text': 'x' * 50} for i in range(3000)]}   # well over 100 KB
    with engine.begin() as conn:
        conn.execute(probe.insert(), [{'id': 1, 'doc': {'a': 1, 'ü': 'é'}}, {'id': 2, 'doc': big},
                                      {'id': 3, 'doc': None}])
    with engine.connect() as conn:
        rows = {r.id: r.doc for r in conn.execute(select(probe))}
    assert rows[1] == {'a': 1, 'ü': 'é'} and rows[2] == big and rows[3] is None


def test_keys_are_bounded_and_the_boolean_default_applies(engine):
    for table, column in (('keys', 'name'), ('process', 'pid'), ('query_history', 'dbname')):
        assert db.metadata.tables[table].columns[column].type.length == 255
    assert db.metadata.tables['cde_project_asset'].columns['path'].type.length == 512
    target = db.metadata.tables['cde_endpoint_database_target']
    assert str(target.columns['registration_credentials'].server_default.arg) in ('false', 'false()', 'False')
    keys = db.metadata.tables['keys']   # "value" is reserved in Firebird: Core quotes it
    with engine.begin() as conn:
        conn.execute(keys.insert().values(name='k', value='v'))
        assert conn.execute(select(keys.c.value).where(keys.c.name == 'k')).scalar() == 'v'
