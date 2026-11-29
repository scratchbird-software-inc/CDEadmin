##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""One-time import of a legacy SQLite ``designs.db`` into ``designs.fdb``.

The design store used SQLite until 2026-11-29.  This reads the old file (read
only, never modified or removed) and copies every row into the Firebird store,
table by table in dependency order, keeping identifiers, versions, save-point
history and bindings exactly.  It runs once for a new store that sits beside a
legacy file, or on request, and writes a JSON report next to the new file.

Rows that cannot be stored (a value longer than its Firebird column, or a
constraint the old data broke) are listed in the report and skipped; they are
never silently altered.  Full-text index tables and triggers of the SQLite
file are not copied; Firebird has its own schema for those.
"""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any

from .firebird_connection import Connection, IntegrityError, OperationalError
from .schema import TABLES

_SKIP_TABLES = {'store_meta'}  # created by the new schema, not copied


def legacy_path_for(db_path: str | Path) -> Path | None:
    """The sibling SQLite file a Firebird store at ``db_path`` replaces."""
    path = Path(db_path)
    if path.suffix.lower() != '.fdb':
        return None
    legacy = path.with_suffix('.db')
    return legacy if legacy.is_file() else None


def _open_readonly(path: Path) -> sqlite3.Connection:
    connection = sqlite3.connect(f'file:{path.as_posix()}?mode=ro', uri=True)
    connection.row_factory = sqlite3.Row
    return connection


def _columns(connection: Connection, table: str) -> list[str]:
    return [
        str(r['name']).strip().lower()
        for r in connection.execute(
            'SELECT TRIM(RDB$FIELD_NAME) AS name FROM RDB$RELATION_FIELDS '
            'WHERE TRIM(RDB$RELATION_NAME) = ? ORDER BY RDB$FIELD_POSITION',
            (table.upper(),),
        ).fetchall()
    ]


def import_legacy_designs(
    connection: Connection, legacy: str | Path
) -> dict[str, Any]:
    """Copy every legacy row into ``connection``; return the report."""
    source_path = Path(legacy)
    report: dict[str, Any] = {
        'source': str(source_path), 'tables': {}, 'skipped': [],
    }
    source = _open_readonly(source_path)
    try:
        present = {
            r[0] for r in source.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table'"
            ).fetchall()
        }
        for table, _ddl in TABLES:
            if table in _SKIP_TABLES or table not in present:
                continue
            target_cols = _columns(connection, table)
            source_cols = [
                r[1] for r in source.execute(f'PRAGMA table_info({table})')
            ]
            cols = [c for c in source_cols if c in target_cols]
            marks = ', '.join('?' for _ in cols)
            sql = f'INSERT INTO {table} ({", ".join(cols)}) VALUES ({marks})'
            copied = 0
            for row in source.execute(
                f'SELECT {", ".join(cols)} FROM {table}'
            ):
                values = [
                    bytes(v) if isinstance(v, memoryview) else v for v in row
                ]
                try:
                    connection.execute(sql, values)
                    copied += 1
                except (IntegrityError, OperationalError) as error:
                    report['skipped'].append({
                        'table': table,
                        'key': {c: str(v)[:80] for c, v in zip(cols, values)
                                if c in ('id', 'design_id', 'version', 'sha256',
                                         'token_id')},
                        'reason': str(error).splitlines()[0][:300],
                    })
            connection.commit()
            report['tables'][table] = {
                'legacy_rows': source.execute(
                    f'SELECT COUNT(*) FROM {table}'
                ).fetchone()[0],
                'imported': copied,
            }
    finally:
        source.close()
    report['complete'] = not report['skipped']
    return report


def import_into_new_store(
    connection: Connection, db_path: str | Path
) -> dict[str, Any] | None:
    """Import the legacy file beside a freshly created store, once.

    Returns the report, or ``None`` when there is nothing to import or an
    import already ran.  The report is also saved as
    ``<store>.legacy-import.json``.
    """
    legacy = legacy_path_for(db_path)
    if legacy is None:
        return None
    done = connection.execute(
        "SELECT 1 FROM store_meta WHERE meta_key = 'legacy_import'"
    ).fetchone()
    if done is not None:
        return None
    report = import_legacy_designs(connection, legacy)
    connection.upsert(
        'store_meta', {'meta_key': 'legacy_import'},
        {'meta_value': ('complete' if report['complete'] else 'partial')},
    )
    connection.commit()
    try:
        Path(str(db_path) + '.legacy-import.json').write_text(
            json.dumps(report, indent=2, sort_keys=True), encoding='utf-8'
        )
    except OSError:
        pass
    return report
