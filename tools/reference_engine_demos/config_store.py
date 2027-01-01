# SPDX-License-Identifier: PostgreSQL
"""Open ScratchBird Studio's local configuration store (Firebird) for the demo scripts.

The store is ``cdeadmin.fdb``.  An old ``cdeadmin.db`` path is mapped to it so
existing command lines keep working.  The file is never created here: start the
application once (it imports a SQLite ``cdeadmin.db`` on first start), then run
the script.
"""
from __future__ import annotations

import sys
from pathlib import Path

WEB_DIR = Path(__file__).resolve().parents[2] / "web"
if str(WEB_DIR) not in sys.path:
    sys.path.insert(0, str(WEB_DIR))

from pgadmin.cdeadmin.design_store.firebird_connection import open_database  # noqa: E402

DEFAULT_CONFIG_DB = Path.home() / ".cdeadmin" / "cdeadmin.fdb"
FIRST_USER_SQL = 'SELECT FIRST 1 id FROM "user" ORDER BY id'


def config_path(path) -> Path:
    path = Path(path).expanduser()
    return path.with_suffix(".fdb") if path.suffix == ".db" else path


def open_config(path):
    """Return an open connection to an existing configuration store."""
    target = config_path(path)
    if not target.is_file():
        raise SystemExit(
            f"No configuration store at {target}. Start ScratchBird Studio once so it "
            "creates (or imports) the Firebird store, then run this again."
        )
    connection, _created = open_database(target)
    return connection
