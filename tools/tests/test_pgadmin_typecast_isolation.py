"""pgAdmin's text type casters must not change what other psycopg connections return.

Importing the inherited driver used to register its loaders on psycopg's process-wide
registry, so every other connection in the application (the provider tree, the native
dump, server status) got bigint, float, numeric, date and bytea values as strings.
They now live on a private map that only pgAdmin's own connections use.
"""
import sys
from pathlib import Path

import psycopg
from psycopg.pq import Format

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT / 'web') not in sys.path:
    sys.path.insert(0, str(ROOT / 'web'))

from pgadmin.utils.driver.psycopg3 import typecast  # noqa: E402

BIGINT, FLOAT8, NUMERIC, TIMESTAMPTZ, BYTEA = 20, 701, 1700, 1184, 17


def test_global_psycopg_map_still_returns_native_python_values():
    for oid in (BIGINT, FLOAT8, NUMERIC, TIMESTAMPTZ, BYTEA):
        loader = psycopg.adapters.get_loader(oid, Format.TEXT)
        assert loader is not None and not issubclass(loader, typecast.TextLoaderpgAdmin), oid


def test_pgadmin_connections_still_get_text_for_those_types():
    for oid in (BIGINT, FLOAT8, NUMERIC, TIMESTAMPTZ, BYTEA):
        loader = typecast.PGADMIN_ADAPTERS.get_loader(oid, Format.TEXT)
        assert issubclass(loader, typecast.TextLoaderpgAdmin), oid
