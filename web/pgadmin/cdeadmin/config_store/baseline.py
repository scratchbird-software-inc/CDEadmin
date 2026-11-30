# SPDX-License-Identifier: PostgreSQL
"""A new configuration store starts from the models, not from the migrations.

The 72 revisions in ``migrations/versions`` are pgAdmin's history and are
written for SQLite and PostgreSQL.  A Firebird store is created from the
current models in one step and stamped with the head revision, so only later
revisions run on it.  ``create_baseline`` does that; ``current_revision`` and
``head_revision`` let callers check a store is up to date.
"""

from __future__ import annotations

import os

from alembic.config import Config
from alembic.runtime.migration import MigrationContext
from alembic.script import ScriptDirectory

from . import alembic_impl  # noqa: F401  (registers the Firebird implementation)

MIGRATIONS_DIR = os.path.normpath(os.path.join(
    os.path.dirname(__file__), os.pardir, os.pardir, os.pardir, 'migrations'))


def _script(migrations_dir: str | None = None) -> ScriptDirectory:
    config = Config()
    config.set_main_option('script_location', str(migrations_dir or MIGRATIONS_DIR))
    return ScriptDirectory.from_config(config)


def head_revision(migrations_dir: str | None = None) -> str:
    return _script(migrations_dir).get_current_head()


def current_revision(engine) -> str | None:
    with engine.connect() as connection:
        return MigrationContext.configure(connection).get_current_revision()


def create_baseline(engine, metadata, migrations_dir: str | None = None) -> str:
    """Create every table of ``metadata`` and stamp the head revision.

    Refuses a store that already holds tables, so it never overwrites data.
    Returns the revision stamped.
    """
    from sqlalchemy import inspect

    if inspect(engine).get_table_names():
        raise RuntimeError('The configuration store already has tables; '
                           'it is upgraded with migrations, not rebuilt.')
    metadata.create_all(engine)
    script = _script(migrations_dir)
    head = script.get_current_head()
    with engine.connect() as connection:
        context = MigrationContext.configure(connection)
        context.impl.start_migrations()   # the version table, committed first
        context.stamp(script, head)
        connection.commit()
    return head
