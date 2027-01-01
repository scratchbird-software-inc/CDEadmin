##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""The schedule table made before 28 December 2026 is taken to its new shape and back, with its rows, on both kinds of configuration store.

Firebird, the normal store, refused the first version of this step, so an existing installation could not start."""

import importlib.util
import os
from pathlib import Path

import pytest
import sqlalchemy as sa
from alembic.migration import MigrationContext
from alembic.operations import Operations

STEP = Path(__file__).resolve().parents[2] / 'web/migrations/versions/cde_dd_schedule_kinds_v1_.py'
TABLE = 'cde_dd_etl_schedule'


def step():
    spec = importlib.util.spec_from_file_location('schedule_kinds_step', STEP)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def run(engine, name):
    module = step()
    with engine.connect() as connection:
        context = MigrationContext.configure(connection)
        with context.begin_transaction(), Operations.context(context):
            getattr(module, name)()
        connection.commit()


def engines(tmp_path, kind):
    if kind == 'sqlite':
        return sa.create_engine('sqlite:///%s' % (tmp_path / 'store.db'))
    if not os.environ.get('FIREBIRD'):
        pytest.skip('the embedded Firebird runtime is not set up')
    import pgadmin.cdeadmin.config_store.alembic_impl  # noqa: F401  (teaches the migration tool this dialect)
    from pgadmin.cdeadmin.config_store.firebird_dialect import config_store_url
    return sa.create_engine(config_store_url(tmp_path / 'store.fdb'))


@pytest.mark.parametrize('kind', ['sqlite', 'firebird'])
def test_rows_and_the_unique_rule_survive_both_ways(tmp_path, kind):
    engine = engines(tmp_path, kind)
    old = sa.Table(TABLE, sa.MetaData(), sa.Column('id', sa.String(36), primary_key=True), sa.Column('user_id', sa.Integer, nullable=False),
                   sa.Column('pipeline_id', sa.String(36), nullable=False), sa.Column('pipeline_version', sa.Integer, nullable=False),
                   sa.UniqueConstraint('user_id', 'pipeline_id', name='uq_cde_dd_etl_schedule_pipeline'))
    old.metadata.create_all(engine)
    with engine.begin() as c:
        c.execute(old.insert(), [{'id': 'a', 'user_id': 1, 'pipeline_id': 'p', 'pipeline_version': 3}])

    run(engine, 'upgrade')
    with engine.begin() as c:
        assert [tuple(r) for r in c.execute(sa.text('SELECT id, subject_id, subject_version, kind FROM %s' % TABLE))] == [('a', 'p', 3, 'pipeline')]
    new = sa.text("INSERT INTO %s (id, user_id, subject_id, subject_version, kind) VALUES (:id, 1, :subject, 1, :kind)" % TABLE)
    with pytest.raises(sa.exc.DatabaseError), engine.begin() as c:     # still one schedule for a user and a subject
        c.execute(new, {'id': 'b', 'subject': 'p', 'kind': 'pipeline'})
    with engine.begin() as c:
        c.execute(new, {'id': 'c', 'subject': '7', 'kind': 'replication'})

    run(engine, 'downgrade')
    with engine.begin() as c:
        assert [tuple(r) for r in c.execute(sa.text('SELECT id, pipeline_id, pipeline_version FROM %s' % TABLE))] == [('a', 'p', 3)]
    engine.dispose()
