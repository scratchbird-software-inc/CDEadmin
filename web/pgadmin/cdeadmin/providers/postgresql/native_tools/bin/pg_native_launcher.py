#!/usr/bin/env python3
# Starts the native dump / restore / script run with the command line the inherited Backup and Restore dialogs
# build for pg_dump, pg_restore and psql (see pgadmin/cdeadmin/providers/postgresql/pg_native_cli.py).
# This file is alone in its directory on purpose: the provider package has modules named like standard-library
# ones, so it must never be the directory Python puts first on sys.path.
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), *(['..'] * 6))))
from pgadmin.cdeadmin.providers.postgresql.pg_native_cli import main  # noqa: E402

if __name__ == '__main__':
    sys.exit(main())
