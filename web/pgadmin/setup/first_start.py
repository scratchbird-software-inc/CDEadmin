##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Creating or upgrading the configuration database. The start of Studio does it itself, and so does the command line (web/setup.py)."""

import os

import config
from pgadmin.model import db, Version, \
    SCHEMA_VERSION as CURRENT_SCHEMA_VERSION
from .data_directory import create_app_data_directory
from .db_upgrade import db_upgrade


def first_start(app):
    """Create the folders and the database, or bring the database up to date."""
    create_app_data_directory(config)

    print("ScratchBird Studio - Application Initialisation")
    print("======================================\n")

    def run_migration_for_sqlite():
        # See pgadmin/__init__.py:run_migration_for_sqlite — tighten the
        # umask so SQLite creates the DB file at 0o600 directly rather
        # than relying on the post-hoc chmod (which has a TOCTOU window
        # between create and chmod).
        _saved_umask = os.umask(0o077)
        try:
            with app.app_context():
                # Run migration for the first time i.e. create database
                from config import SQLITE_PATH
                if not os.path.exists(SQLITE_PATH):
                    db_upgrade(app, one_transaction=True)
                else:
                    version = Version.query.filter_by(name='ConfigDB').first()
                    schema_version = version.value

                    # Run migration if current schema version is greater
                    # than the schema version stored in version table
                    if CURRENT_SCHEMA_VERSION >= schema_version:
                        db_upgrade(app)

                    # Update schema version to the latest
                    if CURRENT_SCHEMA_VERSION > schema_version:
                        version = Version.query.filter_by(
                            name='ConfigDB').first()
                        version.value = CURRENT_SCHEMA_VERSION
                        db.session.commit()
        finally:
            os.umask(_saved_umask)

        if os.name != 'nt':
            os.chmod(config.SQLITE_PATH, 0o600)

    def run_migration_for_others():
        with app.app_context():
            version = Version.query.filter_by(name='ConfigDB').first()
            if version == -1:
                db_upgrade(app)
            else:
                schema_version = version.value

                # Run migration if current schema version is greater than the
                # schema version stored in version table
                if CURRENT_SCHEMA_VERSION >= schema_version:
                    db_upgrade(app)

                # Update schema version to the latest
                if CURRENT_SCHEMA_VERSION > schema_version:
                    version = Version.query.filter_by(name='ConfigDB').first()
                    version.value = CURRENT_SCHEMA_VERSION
                    db.session.commit()

    # Run the migration as per specified by the user.
    if config.CONFIG_DATABASE_URI is not None and \
            len(config.CONFIG_DATABASE_URI) > 0:
        run_migration_for_others()
    else:
        run_migration_for_sqlite()
