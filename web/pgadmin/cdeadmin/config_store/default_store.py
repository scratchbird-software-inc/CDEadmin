# SPDX-License-Identifier: PostgreSQL
"""The default configuration store: ``<name>.fdb`` beside the former SQLite file.

With no ``CONFIG_DATABASE_URI`` the application uses a Firebird file named
after ``SQLITE_PATH`` (``cdeadmin.db`` -> ``cdeadmin.fdb``).  When only the
SQLite file exists it is imported once and left untouched.  Setting
``CDEADMIN_CONFIG_STORE=sqlite`` keeps the SQLite store (for upgrading an old
file to the head revision before its import).
"""

from __future__ import annotations

import logging
import os
from pathlib import Path

LEGACY_ENV = 'CDEADMIN_CONFIG_STORE'
log = logging.getLogger(__name__)


def firebird_path_for(sqlite_path: str) -> Path:
    return Path(sqlite_path).with_suffix('.fdb')


def uses_legacy_sqlite() -> bool:
    return os.environ.get(LEGACY_ENV, '').strip().lower() == 'sqlite'


def default_store_uri(sqlite_path: str) -> str:
    """URL of the default Firebird store, importing the SQLite file if needed."""
    from ..user_config_db.service import _load_firebird_driver
    from .firebird_dialect import config_store_url

    _load_firebird_driver()        # before the first connection: otherwise the driver takes whatever Firebird library the system has
    target = firebird_path_for(sqlite_path)
    legacy = Path(sqlite_path)
    if not target.exists() and legacy.is_file() and legacy.stat().st_size:
        from .importer import import_into_new_store   # loads alembic: only for an import
        report = import_into_new_store(legacy, target)
        log.warning('Imported %s rows from %s into %s (the SQLite file is unchanged).',
                    report.total, legacy, target)
    return config_store_url(target)
