##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

from alembic import context
from sqlalchemy import engine_from_config, event, pool
import logging

# Registers Alembic's implementation for the Firebird configuration store. Without it the application's own upgrade
# fails with KeyError: 'firebird.scratchrobin' the first time a migration has to run on a Firebird store.
from pgadmin.cdeadmin.config_store import alembic_impl  # noqa: F401

# this is the Alembic Config object, which provides
# access to the values within the .ini file in use.
config = context.config

# Interpret the config file for Python logging.
# This line sets up loggers basically.
logger = logging.getLogger('alembic.env')

# add your model's MetaData object here
# for 'autogenerate' support
# from myapp import mymodel
# target_metadata = mymodel.Base.metadata
from flask import current_app, g
db_url_escaped = \
    current_app.config.get('SQLALCHEMY_DATABASE_URI').replace('%', '%%')
config.set_main_option('sqlalchemy.url', db_url_escaped)
target_metadata = current_app.extensions['migrate'].db.metadata

# other values from the config, defined by the needs of env.py,
# can be acquired:
# my_important_option = config.get_main_option("my_important_option")
# ... etc.


def run_migrations_offline():
    """Run migrations in 'offline' mode.

    This configures the context with just a URL
    and not an Engine, though an Engine is acceptable
    here as well.  By skipping the Engine creation
    we don't even need a DBAPI to be available.

    Calls to context.execute() here emit the given string to the
    script output.

    """
    url = config.get_main_option("sqlalchemy.url")
    context.configure(url=url)

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online():
    """Run migrations in 'online' mode.

    In this scenario we need to create an Engine
    and associate a connection with the context.

    """

    # this callback is used to prevent an auto-migration from being generated
    # when there are no changes to the schema
    # reference: http://alembic.readthedocs.org/en/latest/cookbook.html
    def process_revision_directives(context, revision, directives):
        if getattr(config.cmd_opts, 'autogenerate', False):
            script = directives[0]
            if script.upgrade_ops.is_empty():
                directives[:] = []
                logger.info('No changes in schema detected.')

    engine = engine_from_config(config.get_section(config.config_ini_section),
                                prefix='sqlalchemy.',
                                poolclass=pool.NullPool)

    # A fresh SQLite database is built in one transaction. The sqlite3
    # module opens transactions only for data changes, so each DDL statement
    # would otherwise commit (and sync) on its own. SQLAlchemy's documented
    # pysqlite recipe: the driver stays in autocommit and SQLAlchemy emits
    # BEGIN, so alembic's transaction covers every migration. Upgrades of an
    # existing database keep the previous per-statement behaviour.
    options = dict(current_app.extensions['migrate'].configure_args)
    if (engine.dialect.name == 'sqlite' and
            getattr(g, 'migrate_in_one_transaction', False)):
        @event.listens_for(engine, 'connect')
        def _driver_autocommit(dbapi_connection, _record):
            dbapi_connection.isolation_level = None

        @event.listens_for(engine, 'begin')
        def _begin(connection):
            connection.exec_driver_sql('BEGIN')
        options['transactional_ddl'] = True

    connection = engine.connect()
    context.configure(connection=connection,
                      target_metadata=target_metadata,
                      process_revision_directives=process_revision_directives,
                      **options)

    try:
        with context.begin_transaction():
            context.run_migrations()
        if engine.dialect.name.startswith('firebird'):
            # Firebird DDL is not transactional here (see
            # pgadmin/cdeadmin/config_store/alembic_impl.py); keep the
            # revision stamps that the last step wrote.
            connection.commit()
    finally:
        connection.close()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
