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


def _store(tmp_path):
    return create_engine(config_store_url(tmp_path / 'baseline.fdb'))


def test_baseline_creates_the_models_and_stamps_the_head_revision(tmp_path):
    from pgadmin.cdeadmin.config_store.baseline import create_baseline, current_revision, head_revision
    eng = _store(tmp_path)
    try:
        head = create_baseline(eng, db.metadata)
        assert head == head_revision() and current_revision(eng) == head
        assert head == 'cde_dd_schedule_kinds_v1'  # update when a migration is added
        with pytest.raises(RuntimeError):            # never rebuilds a store that has tables
            create_baseline(eng, db.metadata)
    finally:
        eng.dispose()


def test_a_later_migration_runs_on_the_firebird_store(tmp_path):
    """Alembic add/drop column and the version table work through the Firebird implementation."""
    from alembic import command
    from alembic.config import Config
    from pgadmin.cdeadmin.config_store import alembic_impl  # noqa: F401
    from pgadmin.cdeadmin.config_store.baseline import current_revision

    url = config_store_url(tmp_path / 'migrated.fdb')
    scripts = tmp_path / 'scripts'
    (scripts / 'versions').mkdir(parents=True)
    (scripts / 'script.py.mako').write_text(
        '"""${message}"""\nrevision = ${repr(up_revision)}\ndown_revision = ${repr(down_revision)}\n'
        '\ndef upgrade():\n    pass\n\ndef downgrade():\n    pass\n')
    (scripts / 'env.py').write_text(
        'from alembic import context\nfrom sqlalchemy import create_engine\n'
        'engine = create_engine(context.config.get_main_option("sqlalchemy.url"))\n'
        'try:\n'
        '    with engine.connect() as connection:\n'
        '        context.configure(connection=connection)\n'
        '        context.run_migrations()\n'
        '        connection.commit()\n'
        'finally:\n'
        '    engine.dispose()\n')   # a pooled Firebird connection must not outlive its engine
    (scripts / 'versions' / 'r1.py').write_text(
        'import sqlalchemy as sa\nfrom alembic import op\n'
        'revision = "r1"\ndown_revision = None\n'
        'def upgrade():\n'
        '    op.create_table("t", sa.Column("id", sa.Integer, primary_key=True))\n'
        'def downgrade():\n    pass\n')
    (scripts / 'versions' / 'r2.py').write_text(
        'import sqlalchemy as sa\nfrom alembic import op\n'
        'revision = "r2"\ndown_revision = "r1"\n'
        'def upgrade():\n'
        '    op.add_column("t", sa.Column("note", sa.String(40)))\n'
        '    op.add_column("t", sa.Column("gone", sa.Integer))\n'
        '    op.drop_column("t", "gone")\n'
        'def downgrade():\n    pass\n')
    (scripts / 'versions' / 'r3.py').write_text(
        'import sqlalchemy as sa\nfrom alembic import op\n'
        'revision = "r3"\ndown_revision = "r2"\n'
        'def upgrade():\n'
        '    op.alter_column("t", "note", existing_type=sa.String(40), type_=sa.String(80))\n'
        '    op.alter_column("t", "note", existing_type=sa.String(80), nullable=False,\n'
        '                    existing_server_default=None, server_default="n/a")\n'
        '    op.alter_column("t", "note", existing_type=sa.String(80), existing_nullable=False,\n'
        '                    server_default=None)\n'
        '    op.alter_column("t", "note", existing_type=sa.String(80), nullable=True)\n'
        '    op.alter_column("t", "note", existing_type=sa.String(80), new_column_name="remark")\n'
        '    op.create_index("ix_t_remark", "t", ["remark"])\n'
        '    op.drop_index("ix_t_remark", table_name="t")\n'
        '    op.create_unique_constraint("uq_t_remark", "t", ["remark"])\n'
        '    op.drop_constraint("uq_t_remark", "t", type_="unique")\n'
        'def downgrade():\n    pass\n')
    (scripts / 'versions' / 'r4.py').write_text(
        'from alembic import op\n'
        'revision = "r4"\ndown_revision = "r3"\n'
        'def upgrade():\n    op.rename_table("t", "t2")\n'
        'def downgrade():\n    pass\n')
    cfg = Config()
    cfg.set_main_option('script_location', str(scripts))
    cfg.set_main_option('sqlalchemy.url', url.replace('%', '%%'))
    command.upgrade(cfg, 'r3')
    eng = create_engine(url)
    try:
        assert current_revision(eng) == 'r3'
        columns = {c['name']: c for c in inspect(eng).get_columns('t')}
        assert list(columns) == ['id', 'remark']                    # added, dropped, renamed
        assert columns['remark']['type'].length == 80 and columns['remark']['nullable']
        assert inspect(eng).get_indexes('t') == []
    finally:
        eng.dispose()
    with pytest.raises(NotImplementedError, match='cannot rename a table'):
        command.upgrade(cfg, 'r4')
    eng = create_engine(url)
    try:
        assert current_revision(eng) == 'r3'                        # the failed step left the stamp
    finally:
        eng.dispose()


def test_the_real_env_py_upgrades_a_firebird_store(tmp_path):
    """``web/migrations/env.py`` itself runs a new revision and keeps its stamp."""
    import shutil
    from pathlib import Path
    import flask
    import flask_migrate
    from pgadmin.cdeadmin.config_store import alembic_impl  # noqa: F401
    from pgadmin.cdeadmin.config_store.baseline import (
        create_baseline, current_revision, head_revision)
    from pgadmin.cdeadmin.config_store.firebird_dialect import register as register_dialect

    register_dialect()
    url = config_store_url(tmp_path / 'upgrade.fdb')
    eng = create_engine(url)
    try:
        head = create_baseline(eng, db.metadata)
    finally:
        eng.dispose()

    folder = tmp_path / 'migrations'
    shutil.copytree(Path(__file__).resolve().parents[2] / 'web' / 'migrations', folder,
                    ignore=shutil.ignore_patterns('__pycache__'))
    (folder / 'versions' / 'zz_next.py').write_text(
        'import sqlalchemy as sa\nfrom alembic import op\n'
        'revision = "zz_next"\ndown_revision = %r\n'
        'def upgrade():\n'
        '    op.add_column("servergroup", sa.Column("zz_note", sa.String(40)))\n'
        'def downgrade():\n    pass\n' % head)

    app = flask.Flask('upgrade')
    app.config['SQLALCHEMY_DATABASE_URI'] = url
    app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
    db.init_app(app)
    from flask_migrate import Migrate
    Migrate(app, db)
    with app.app_context():
        flask.g.x_arg = []
        flask.g.migrate_in_one_transaction = False
        flask_migrate.upgrade(str(folder))
        db.engine.dispose()

    eng = create_engine(url)
    try:
        assert current_revision(eng) == 'zz_next'
        assert 'zz_note' in [c['name'] for c in inspect(eng).get_columns("servergroup")]
    finally:
        eng.dispose()


def test_seed_writes_the_rows_a_fresh_install_starts_with(tmp_path):
    from sqlalchemy.orm import Session
    from pgadmin.model import (Keys, Macros, ModulePreference, PreferenceCategory,
                               Role, ServerGroup, User, Version)
    from pgadmin.cdeadmin.config_store.baseline import create_baseline
    from pgadmin.cdeadmin.config_store.seed import seed_baseline

    eng = create_engine(config_store_url(tmp_path / 'seed.fdb'))
    try:
        create_baseline(eng, db.metadata)
        with Session(eng) as session:
            seed_baseline(session, schema_version=61, email='a@b.co', password_hash='$pbkdf2-sha512$x')
            session.commit()
        with Session(eng) as session:
            assert session.get(Version, 'ConfigDB').value == 61
            roles = {r.name: r for r in session.query(Role)}
            assert set(roles) == {'Administrator', 'User'}
            assert roles['User'].permissions == ['object_register_server', 'tools_q']
            assert {k.name for k in session.query(Keys)} == {
                'CSRF_SESSION_KEY', 'SECRET_KEY', 'SECURITY_PASSWORD_SALT'}
            assert session.query(Macros).count() == 22
            user = session.query(User).one()
            assert (user.username, user.auth_source, user.active) == ('a@b.co', 'internal', True)
            assert [r.name for r in user.roles] == ['Administrator']
            assert session.query(ServerGroup).one().name == 'Servers'
            assert session.query(ModulePreference).one().name == 'editor'
            assert session.query(PreferenceCategory).count() == 3
    finally:
        eng.dispose()


def _sqlite_store_at_head(path):
    from sqlalchemy.orm import Session
    from alembic.runtime.migration import MigrationContext
    from pgadmin.cdeadmin.config_store.baseline import head_revision
    from pgadmin.cdeadmin.config_store.seed import seed_baseline
    src = create_engine(f'sqlite:///{path}')
    db.metadata.create_all(src)
    with src.begin() as conn:
        conn.execute(text('CREATE TABLE alembic_version (version_num VARCHAR(32) NOT NULL PRIMARY KEY)'))
        conn.execute(text('INSERT INTO alembic_version VALUES (:v)'), {'v': head_revision()})
    with Session(src) as session:
        seed_baseline(session, schema_version=61, email='a@b.co', password_hash='$pbkdf2-sha512$x')
        session.commit()
    return src


def test_import_copies_a_sqlite_store_keeping_ids_and_repairing_nulls(tmp_path):
    from pgadmin.cdeadmin.config_store.importer import import_into_new_store
    src = _sqlite_store_at_head(tmp_path / 'old.db')
    with src.begin() as conn:
        server = db.metadata.tables['server']
        conn.execute(server.insert().values(
            id=7, user_id=1, servergroup_id=1, name='old', port=5432, username='u',
            save_password=0, use_ssh_tunnel=0, tunnel_authentication=0, tunnel_prompt_password=0,
            shared=False, connection_params={'k': 1}))
    src.dispose()
    before = (tmp_path / 'old.db').read_bytes()
    report = import_into_new_store(tmp_path / 'old.db', tmp_path / 'new.fdb')
    assert report.copied['server'] == 1 and report.repaired == {}
    assert (tmp_path / 'old.db').read_bytes() == before
    eng = create_engine(config_store_url(tmp_path / 'new.fdb'))
    try:
        with eng.connect() as conn:
            row = conn.execute(select(db.metadata.tables['server'])).one()
            assert row.id == 7 and row.shared is False and row.connection_params == {'k': 1}
            assert conn.execute(select(db.metadata.tables['user'].c.username)).scalar() == 'a@b.co'
            # a new row continues after the highest imported id
            conn.execute(db.metadata.tables['servergroup'].insert().values(user_id=1, name='more'))
            assert conn.execute(select(db.metadata.tables['servergroup'].c.id).order_by(
                db.metadata.tables['servergroup'].c.id.desc())).first()[0] == 2
    finally:
        eng.dispose()


def test_import_refuses_an_older_revision_and_an_existing_target(tmp_path):
    from pgadmin.cdeadmin.config_store.importer import ImportRefused, import_into_new_store
    src = _sqlite_store_at_head(tmp_path / 'old.db')
    with src.begin() as conn:
        conn.execute(text("UPDATE alembic_version SET version_num = 'older'"))
    src.dispose()
    with pytest.raises(ImportRefused, match='older'):
        import_into_new_store(tmp_path / 'old.db', tmp_path / 'n.fdb')
    assert not (tmp_path / 'n.fdb').exists()
    (tmp_path / 'there.fdb').write_bytes(b'x')
    with pytest.raises(ImportRefused, match='already exists'):
        import_into_new_store(tmp_path / 'old.db', tmp_path / 'there.fdb')


def test_a_null_in_a_not_null_column_takes_the_model_default():
    from pgadmin.cdeadmin.config_store.importer import _fill_for
    assert _fill_for(db.metadata.tables['server'].c.shared) is False
    assert _fill_for(db.metadata.tables['cde_endpoint_database_target'].c.registration_credentials) is False


def test_the_application_upgrade_environment_registers_the_firebird_alembic_impl():
    """The upgrade run by the application loads migrations/env.py, not the baseline module: it must register the impl itself."""
    from pathlib import Path
    env = (Path(__file__).resolve().parents[2] / 'web/migrations/env.py').read_text(encoding='utf-8')
    assert 'from pgadmin.cdeadmin.config_store import alembic_impl' in env


def test_the_store_uses_the_firebird_library_it_was_given(tmp_path):
    """A program start opens the store before any Firebird provider is loaded. Without this the driver took the library of the system."""
    import os
    import subprocess
    import sys
    from pathlib import Path
    library = tmp_path / 'lib' / 'libfbclient.so.5.0.4'
    library.parent.mkdir()
    library.write_bytes(b'')
    (tmp_path / 'a.fdb').write_bytes(b'')       # a store that exists already: making a new one chose the library itself
    code = ("import sys; sys.path.insert(0, 'web')\n"
            "from pgadmin.cdeadmin.config_store.default_store import default_store_uri\n"
            "default_store_uri(%r)\nimport firebird.driver as d\nprint(d.driver_config.fb_client_library.value)" % str(tmp_path / 'a.db'))
    out = subprocess.run([sys.executable, '-c', code], cwd=Path(__file__).resolve().parents[2], capture_output=True, text=True, timeout=60,
                         env={**os.environ, 'CDEADMIN_FIREBIRD_CLIENT_LIBRARY': str(library)})
    assert out.stdout.strip().endswith(str(library)), out.stdout + out.stderr[-500:]
