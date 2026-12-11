"""The local monitoring-history store: a dedicated Firebird file, ``monitoring_history.fdb``.

History is high volume, so it has its own file beside the design store rather than sharing the configuration
database or ``work.fdb`` (the same reason BI result sets are kept apart). ``MonitoringHistory`` writes
named-parameter SQL for a DB-API destination; this module gives it a connection over the local store's
Firebird driver and translates the two spellings Firebird does not share (named parameters, ``LIMIT``).
"""
import os
import re
import threading
from pathlib import Path

from pgadmin.cdeadmin.design_store.firebird_connection import open_database, table_names

SCHEMA = (
    ('cde_monitor_history', '''CREATE TABLE cde_monitor_history (
        record_id   VARCHAR(64) NOT NULL PRIMARY KEY,
        namespace   VARCHAR(128) NOT NULL,
        scope_id    VARCHAR(64) NOT NULL,
        tier        VARCHAR(8) NOT NULL,
        observed_us BIGINT NOT NULL,
        ingested_us BIGINT NOT NULL,
        payload     BLOB SUB_TYPE TEXT NOT NULL)'''),
    ('cde_monitor_history_version', 'CREATE TABLE cde_monitor_history_version (version INTEGER NOT NULL)'),
)
INDEX = ('cde_monitor_history_scope',
         'CREATE INDEX cde_monitor_history_scope ON cde_monitor_history (namespace, scope_id, tier, observed_us)')

_NAMED = re.compile(r'(?<![\w:]):([A-Za-z_]\w*)')
_lock = threading.Lock()
_ready = set()


def default_history_path():
    explicit = os.environ.get('CDEADMIN_MONITORING_HISTORY_PATH')
    if explicit:
        return explicit
    from pgadmin.cdeadmin.design_store.service import default_store_path
    return str(Path(default_store_path()).with_name('monitoring_history.fdb'))


def translate(sql, params):
    """Named parameters become positional; ``LIMIT :n`` becomes Firebird's ``ROWS :n``."""
    sql = re.sub(r'\bLIMIT\s+(:\w+)', r'ROWS \1', sql)
    names = _NAMED.findall(sql)
    return _NAMED.sub('?', sql), tuple((params or {})[name] for name in names)


class _Cursor:
    def __init__(self, connection):
        self._connection, self._result = connection, None

    def execute(self, sql, params=None):
        sql, values = translate(sql, params)
        self._result = self._connection.execute(sql, values)

    def fetchone(self):
        row = self._result.fetchone() if self._result is not None else None
        return None if row is None else tuple(row)

    def fetchall(self):
        return [tuple(row) for row in self._result.fetchall()] if self._result is not None else []


class _Connection:
    def __init__(self, native):
        self._native = native

    def cursor(self):
        return _Cursor(self._native)

    def commit(self):
        self._native.commit()

    def rollback(self):
        self._native.rollback()

    def close(self):
        self._native.close()


def ensure_schema(path):
    """Create the tables once per file. Safe to repeat; never alters rows."""
    with _lock:
        if path in _ready and os.path.exists(path):
            return
        native, _created = open_database(path)
        try:
            have = table_names(native)
            for name, ddl in SCHEMA:
                if name not in have:
                    native.execute(ddl)
            native.commit()
            if native.execute('SELECT COUNT(*) FROM cde_monitor_history_version').fetchone()[0] == 0:
                native.execute('INSERT INTO cde_monitor_history_version (version) VALUES (1)')
            existing = {str(row[0]).strip().lower() for row in native.execute('SELECT RDB$INDEX_NAME FROM RDB$INDICES').fetchall()}
            if INDEX[0] not in existing:
                native.execute(INDEX[1])
            native.commit()
        finally:
            native.close()
        _ready.add(path)


def connector(path):
    def connect():
        ensure_schema(path)
        native, _created = open_database(path)
        return _Connection(native)
    return connect
