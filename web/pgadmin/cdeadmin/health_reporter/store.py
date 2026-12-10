##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Health Reporter's local store, ``health.fdb`` (HR-D8).

A separate local Firebird file beside the design store: the imported configuration, the current states, recent results in full, hourly and
daily summaries, state events and the command run log. It holds no credentials and no resource-macro values. Summaries are added to as
results arrive; :meth:`HealthStore.prune` removes what is older than the retention.
"""

from __future__ import annotations

import json
import os
import threading
from pathlib import Path

from pgadmin.cdeadmin.design_store.firebird_connection import open_database, table_names
from pgadmin.cdeadmin.design_store.identifiers import uuid7

from .nagios_parse import Definition, MainConfig
from .state import CheckState

SCHEMA_VERSION = 1
RETENTION_DAYS = {'full': 14, 'hour': 90, 'day': 730}
SPANS = {'hour': 3600, 'day': 86400}

TABLES = (
    ('health_meta', 'CREATE TABLE health_meta (meta_key VARCHAR(80) NOT NULL PRIMARY KEY, meta_value VARCHAR(400) NOT NULL)'),
    ('health_definition', 'CREATE TABLE health_definition (position_no INTEGER NOT NULL PRIMARY KEY, object_type VARCHAR(40) NOT NULL, '
                          'attrs_json BLOB SUB_TYPE TEXT NOT NULL, source_file VARCHAR(500), source_line INTEGER, '
                          'imported_by VARCHAR(200) NOT NULL, imported_at DOUBLE PRECISION NOT NULL)'),
    ('health_option', 'CREATE TABLE health_option (position_no INTEGER NOT NULL PRIMARY KEY, option_name VARCHAR(120) NOT NULL, '
                      'option_value VARCHAR(4000) NOT NULL)'),
    ('health_state', 'CREATE TABLE health_state (object_key VARCHAR(400) NOT NULL PRIMARY KEY, state_json BLOB SUB_TYPE TEXT NOT NULL, '
                     'updated_at DOUBLE PRECISION NOT NULL)'),
    ('health_result', 'CREATE TABLE health_result (id VARCHAR(36) NOT NULL PRIMARY KEY, object_key VARCHAR(400) NOT NULL, '
                      'happened_at DOUBLE PRECISION NOT NULL, state_name VARCHAR(20) NOT NULL, state_type VARCHAR(4) NOT NULL, '
                      'output_text BLOB SUB_TYPE TEXT, perf_json BLOB SUB_TYPE TEXT, duration DOUBLE PRECISION)'),
    ('health_event', 'CREATE TABLE health_event (id VARCHAR(36) NOT NULL PRIMARY KEY, object_key VARCHAR(400) NOT NULL, '
                     'happened_at DOUBLE PRECISION NOT NULL, event_kind VARCHAR(40) NOT NULL, detail VARCHAR(2000))'),
    ('health_run_log', 'CREATE TABLE health_run_log (id VARCHAR(36) NOT NULL PRIMARY KEY, object_key VARCHAR(400) NOT NULL, '
                       'command_name VARCHAR(200) NOT NULL, defined_in VARCHAR(800) NOT NULL, argv_text BLOB SUB_TYPE TEXT, '
                       'exit_code INTEGER, duration DOUBLE PRECISION, happened_at DOUBLE PRECISION NOT NULL)'),
    ('health_rollup', 'CREATE TABLE health_rollup (object_key VARCHAR(400) NOT NULL, metric VARCHAR(220) NOT NULL, '
                      'bucket_span VARCHAR(4) NOT NULL, bucket_start BIGINT NOT NULL, n_count INTEGER NOT NULL, '
                      'total_value DOUBLE PRECISION NOT NULL, low_value DOUBLE PRECISION NOT NULL, high_value DOUBLE PRECISION NOT NULL, '
                      'PRIMARY KEY (object_key, metric, bucket_span, bucket_start))'),
)
INDEXES = (
    ('idx_health_result', 'CREATE INDEX idx_health_result ON health_result(object_key, happened_at)'),
    ('idx_health_result_age', 'CREATE INDEX idx_health_result_age ON health_result(happened_at)'),
    ('idx_health_event', 'CREATE INDEX idx_health_event ON health_event(object_key, happened_at)'),
    ('idx_health_run_age', 'CREATE INDEX idx_health_run_age ON health_run_log(happened_at)'),
    ('idx_health_rollup_age', 'CREATE INDEX idx_health_rollup_age ON health_rollup(bucket_span, bucket_start)'),
)


def default_health_path() -> str:
    explicit = os.environ.get('CDEADMIN_HEALTH_STORE_PATH')
    if explicit:
        return explicit
    from pgadmin.cdeadmin.design_store.service import default_store_path
    return str(Path(default_store_path()).with_name('health.fdb'))


class HealthStore:
    """One connection, held while the engine runs; every method is one transaction."""

    def __init__(self, db_path: str | Path | None = None):
        self.db_path = str(db_path) if db_path is not None else default_health_path()
        self._lock = threading.RLock()
        self._conn = None

    def _run(self, work):
        with self._lock:
            if self._conn is None:
                conn, _created = open_database(self.db_path)
                have = table_names(conn)
                for name, ddl in TABLES:
                    if name not in have:
                        conn.execute(ddl)
                conn.commit()
                present = {str(r[0]).strip().lower() for r in conn.execute('SELECT RDB$INDEX_NAME FROM RDB$INDICES').fetchall()}
                for name, ddl in INDEXES:
                    if name not in present:
                        conn.execute(ddl)
                conn.commit()
                conn.upsert('health_meta', {'meta_key': 'schema_version'}, {'meta_value': str(SCHEMA_VERSION)})
                conn.commit()
                self._conn = conn
            try:
                result = work(self._conn)
                self._conn.commit()
                return result
            except Exception:
                self._conn.rollback()
                raise

    def close(self):
        with self._lock:
            if self._conn is not None:
                self._conn.close()
                self._conn = None

    # -- configuration ------------------------------------------------------------------------------------------------------------

    def replace_configuration(self, definitions, options, imported_by: str, now: float):
        def work(conn):
            conn.execute('DELETE FROM health_definition')
            conn.execute('DELETE FROM health_option')
            for index, item in enumerate(definitions):
                conn.execute('INSERT INTO health_definition (position_no, object_type, attrs_json, source_file, source_line, imported_by, '
                             'imported_at) VALUES (?, ?, ?, ?, ?, ?, ?)',
                             (index, item.type, json.dumps(item.attrs), (item.file or '')[:500], item.line or 0, imported_by[:200], now))
            for index, (name, value) in enumerate(options):
                conn.execute('INSERT INTO health_option (position_no, option_name, option_value) VALUES (?, ?, ?)',
                             (index, name[:120], value[:4000]))
        self._run(work)

    def configuration(self):
        """``(definitions, MainConfig)`` as imported."""
        def work(conn):
            definitions = [Definition(row['object_type'], json.loads(row['attrs_json']), {}, row['source_file'], row['source_line'])
                           for row in conn.execute('SELECT * FROM health_definition ORDER BY position_no').fetchall()]
            options = [(row['option_name'], row['option_value'], 0)
                       for row in conn.execute('SELECT * FROM health_option ORDER BY position_no').fetchall()]
            return definitions, MainConfig(options)
        return self._run(work)

    def imported_by(self) -> str:
        row = self._run(lambda conn: conn.execute('SELECT FIRST 1 imported_by FROM health_definition').fetchone())
        return row['imported_by'] if row else ''

    # -- states and history ---------------------------------------------------------------------------------------------------------

    def states(self) -> dict:
        return self._run(lambda conn: {row['object_key']: CheckState.from_dict(json.loads(row['state_json']))
                                       for row in conn.execute('SELECT object_key, state_json FROM health_state').fetchall()})

    def record(self, records):
        """``records``: ``{'key', 'state', 'events', 'result'?: Outcome, 'run'?: (command, defined_in)}``, all in one transaction."""
        def work(conn):
            for item in records:
                key, state, now = item['key'], item['state'], item['now']
                conn.upsert('health_state', {'object_key': key}, {'state_json': json.dumps(state.as_dict()), 'updated_at': now})
                for event in item.get('events') or ():
                    conn.execute('INSERT INTO health_event (id, object_key, happened_at, event_kind, detail) VALUES (?, ?, ?, ?, ?)',
                                 (uuid7(), key, now, event.kind[:40], event.detail[:2000]))
                outcome = item.get('result')
                if outcome is None:
                    continue
                conn.execute('INSERT INTO health_result (id, object_key, happened_at, state_name, state_type, output_text, perf_json, '
                             'duration) VALUES (?, ?, ?, ?, ?, ?, ?, ?)',
                             (uuid7(), key, now, state.state, state.state_type,
                              '\n'.join(filter(None, (outcome.output, outcome.long_output))), json.dumps(outcome.perf), outcome.duration))
                self._summarise(conn, key, 'state:%s' % state.state, now, 1.0)
                for entry in outcome.perf:
                    self._summarise(conn, key, 'perf:%s' % entry['label'], now, entry['value'])
                run = item.get('run')
                if run and outcome.ran:
                    conn.execute('INSERT INTO health_run_log (id, object_key, command_name, defined_in, argv_text, exit_code, duration, '
                                 'happened_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)',
                                 (uuid7(), key, run[0][:200], run[1][:800], json.dumps(list(outcome.argv)), outcome.exit_code,
                                  outcome.duration, now))
        self._run(work)

    @staticmethod
    def _summarise(conn, key, metric, now, value):
        for span, seconds in SPANS.items():
            keys = (key, metric[:220], span, int(now) // seconds * seconds)
            changed = conn.execute(
                'UPDATE health_rollup SET n_count = n_count + 1, total_value = total_value + ?, low_value = MINVALUE(low_value, ?), '
                'high_value = MAXVALUE(high_value, ?) WHERE object_key = ? AND metric = ? AND bucket_span = ? AND bucket_start = ?',
                (value, value, value) + keys).rowcount
            if not changed:
                conn.execute('INSERT INTO health_rollup (object_key, metric, bucket_span, bucket_start, n_count, total_value, low_value, '
                             'high_value) VALUES (?, ?, ?, ?, 1, ?, ?, ?)', keys + (value, value, value))

    def _rows(self, sql, params=()):
        return self._run(lambda conn: [dict(zip(row.keys(), tuple(row))) if hasattr(row, 'keys') else row
                                       for row in conn.execute(sql, params).fetchall()])

    def results(self, key, limit=100):
        return self._rows('SELECT FIRST %d * FROM health_result WHERE object_key = ? ORDER BY happened_at DESC, id DESC' % int(limit), (key,))

    def events(self, key, limit=100):
        return self._rows('SELECT FIRST %d * FROM health_event WHERE object_key = ? ORDER BY happened_at DESC, id DESC' % int(limit), (key,))

    def run_log(self, key, limit=100):
        return self._rows('SELECT FIRST %d * FROM health_run_log WHERE object_key = ? ORDER BY happened_at DESC, id DESC' % int(limit), (key,))

    def rollups(self, key, span):
        return self._rows('SELECT * FROM health_rollup WHERE object_key = ? AND bucket_span = ? ORDER BY metric, bucket_start', (key, span))

    def prune(self, now: float, retention: dict | None = None):
        days = {**RETENTION_DAYS, **(retention or {})}

        def work(conn):
            for table in ('health_result', 'health_run_log'):
                conn.execute('DELETE FROM %s WHERE happened_at < ?' % table, (now - days['full'] * 86400,))
            for span in SPANS:
                conn.execute('DELETE FROM health_rollup WHERE bucket_span = ? AND bucket_start < ?', (span, int(now - days[span] * 86400)))
            conn.execute('DELETE FROM health_event WHERE happened_at < ?', (now - days['day'] * 86400,))
        self._run(work)
