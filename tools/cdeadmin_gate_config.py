# SPDX-License-Identifier: PostgreSQL
"""Configuration-store access for the qualification gates (Firebird store).

Gates import from here so they need no ``web`` path setup of their own.
"""
import sys
from pathlib import Path

_WEB = str(Path(__file__).resolve().parents[1] / 'web')
if _WEB not in sys.path:
    sys.path.insert(0, _WEB)

from pgadmin.cdeadmin.config_store.local_access import (  # noqa: E402,F401
    FIRST_USER_SQL, config_path, config_transaction, open_existing, snapshot,
)
