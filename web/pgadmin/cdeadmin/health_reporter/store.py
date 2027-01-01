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

SCHEMA_VERSION = 6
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
    ('health_ack', 'CREATE TABLE health_ack (object_key VARCHAR(400) NOT NULL PRIMARY KEY, acked_state VARCHAR(20) NOT NULL, sticky SMALLINT NOT NULL, '
                   'author VARCHAR(200) NOT NULL, comment_text VARCHAR(2000), acked_at DOUBLE PRECISION NOT NULL)'),
    ('health_comment', 'CREATE TABLE health_comment (id VARCHAR(36) NOT NULL PRIMARY KEY, object_key VARCHAR(400) NOT NULL, author VARCHAR(200) NOT NULL, '
                       'comment_text VARCHAR(4000) NOT NULL, created_at DOUBLE PRECISION NOT NULL)'),
    ('health_downtime', 'CREATE TABLE health_downtime (id VARCHAR(36) NOT NULL PRIMARY KEY, object_key VARCHAR(400) NOT NULL, start_at DOUBLE PRECISION NOT NULL, '
                        'end_at DOUBLE PRECISION NOT NULL, include_children SMALLINT NOT NULL, author VARCHAR(200) NOT NULL, comment_text VARCHAR(2000), '
                        'created_at DOUBLE PRECISION NOT NULL, cancelled_at DOUBLE PRECISION)'),
    ('health_force', 'CREATE TABLE health_force (object_key VARCHAR(400) NOT NULL PRIMARY KEY, requested_by VARCHAR(200) NOT NULL, requested_at DOUBLE PRECISION NOT NULL)'),
    ('health_notification', 'CREATE TABLE health_notification (id VARCHAR(36) NOT NULL PRIMARY KEY, object_key VARCHAR(400) NOT NULL, happened_at DOUBLE PRECISION NOT NULL, '
                            'kind VARCHAR(20) NOT NULL, state_name VARCHAR(20), contact VARCHAR(200), outcome VARCHAR(20) NOT NULL, reason VARCHAR(400), delivery VARCHAR(200))'),
    ('health_switch', 'CREATE TABLE health_switch (object_key VARCHAR(400) NOT NULL, switch_name VARCHAR(40) NOT NULL, switch_on SMALLINT NOT NULL, set_by VARCHAR(200) NOT NULL, '
                      'set_at DOUBLE PRECISION NOT NULL, PRIMARY KEY (object_key, switch_name))'),
    ('health_passive', 'CREATE TABLE health_passive (id VARCHAR(36) NOT NULL PRIMARY KEY, object_key VARCHAR(400) NOT NULL, state_name VARCHAR(20) NOT NULL, output_text VARCHAR(4000), '
                       'source VARCHAR(200) NOT NULL, received_at DOUBLE PRECISION NOT NULL)'),
    ('health_flexdown', 'CREATE TABLE health_flexdown (id VARCHAR(36) NOT NULL PRIMARY KEY, object_key VARCHAR(400) NOT NULL, window_start DOUBLE PRECISION NOT NULL, '
                        'window_end DOUBLE PRECISION NOT NULL, duration DOUBLE PRECISION NOT NULL, include_children SMALLINT NOT NULL, author VARCHAR(200) NOT NULL, '
                        'comment_text VARCHAR(2000), created_at DOUBLE PRECISION NOT NULL, cancelled_at DOUBLE PRECISION, triggered_at DOUBLE PRECISION)'),
    ('health_level', 'CREATE TABLE health_level (depth INTEGER NOT NULL PRIMARY KEY, level_name VARCHAR(100) NOT NULL)'),
    ('health_place', 'CREATE TABLE health_place (id VARCHAR(36) NOT NULL PRIMARY KEY, parent_id VARCHAR(36), place_name VARCHAR(200) NOT NULL, sort_no INTEGER NOT NULL)'),
    ('health_placement', 'CREATE TABLE health_placement (object_key VARCHAR(400) NOT NULL PRIMARY KEY, place_id VARCHAR(36) NOT NULL)'),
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

    def set_option(self, name, value):
        """Set a main-configuration option (all earlier copies of it are replaced by one); ``None`` removes it so the default applies."""
        def work(conn):
            conn.execute('DELETE FROM health_option WHERE option_name = ?', (name,))
            if value is not None:
                row = conn.execute('SELECT MAX(position_no) FROM health_option').fetchone()
                conn.execute('INSERT INTO health_option (position_no, option_name, option_value) VALUES (?, ?, ?)', ((row[0] if row and row[0] is not None else -1) + 1, name[:120], str(value)[:4000]))
        self._run(work)

    def positions(self) -> list:
        """The position of each definition, in the order :meth:`configuration` returns them."""
        return self._run(lambda conn: [r[0] for r in conn.execute('SELECT position_no FROM health_definition ORDER BY position_no').fetchall()])

    def add_definition(self, kind, attrs, author, now, source='edited in Studio'):
        def work(conn):
            row = conn.execute('SELECT MAX(position_no) FROM health_definition').fetchone()
            position = (row[0] if row and row[0] is not None else -1) + 1
            conn.execute('INSERT INTO health_definition (position_no, object_type, attrs_json, source_file, source_line, imported_by, imported_at) VALUES (?, ?, ?, ?, ?, ?, ?)',
                         (position, kind, json.dumps(attrs), source, 0, author[:200], now))
            return position
        return self._run(work)

    def update_definition(self, position, attrs):
        self._run(lambda conn: conn.execute('UPDATE health_definition SET attrs_json = ? WHERE position_no = ?', (json.dumps(attrs), position)))

    def delete_definition(self, position):
        self._run(lambda conn: conn.execute('DELETE FROM health_definition WHERE position_no = ?', (position,)))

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

    def results_since(self, since):
        """How many check results were taken in at or after ``since``, and the time of the latest result."""
        rows = self._rows('SELECT COUNT(*) AS n, MAX(happened_at) AS latest FROM health_result WHERE happened_at >= ?', (since,))
        latest = self._rows('SELECT MAX(happened_at) AS latest FROM health_result')
        return (rows[0]['n'] if rows else 0), (latest[0]['latest'] if latest else None)

    def events_between(self, start, end, kinds=None, key=None, limit=2000):
        """Events in a period, oldest first; ``kinds`` and ``key`` narrow them."""
        sql = 'SELECT FIRST %d * FROM health_event WHERE happened_at >= ? AND happened_at < ? ' % int(limit)
        params = [start, end]
        if kinds:
            sql += 'AND event_kind IN (%s) ' % ', '.join('?' for _ in kinds)
            params += list(kinds)
        if key:
            sql += 'AND object_key = ? '
            params.append(key)
        return [{'key': r['object_key'], 'at': r['happened_at'], 'kind': r['event_kind'], 'detail': r['detail'] or ''} for r in self._rows(sql + 'ORDER BY happened_at, id', tuple(params))]

    def last_event_before(self, key, before, kinds):
        found = self._rows('SELECT FIRST 1 * FROM health_event WHERE object_key = ? AND happened_at < ? AND event_kind IN (%s) ORDER BY happened_at DESC, id DESC' % ', '.join('?' for _ in kinds),
                           (key, before, *kinds))
        return {'key': key, 'at': found[0]['happened_at'], 'kind': found[0]['event_kind'], 'detail': found[0]['detail'] or ''} if found else None

    def events(self, key, limit=100):
        return self._rows('SELECT FIRST %d * FROM health_event WHERE object_key = ? ORDER BY happened_at DESC, id DESC' % int(limit), (key,))

    def run_log(self, key, limit=100):
        return self._rows('SELECT FIRST %d * FROM health_run_log WHERE object_key = ? ORDER BY happened_at DESC, id DESC' % int(limit), (key,))

    def rollups(self, key, span):
        return self._rows('SELECT * FROM health_rollup WHERE object_key = ? AND bucket_span = ? ORDER BY metric, bucket_start', (key, span))

    # -- control: acknowledgements, comments, downtime and forced checks (HR-NAG-CTL) --------------------------------------------------

    def _event(self, conn, key, kind, detail, now):
        conn.execute('INSERT INTO health_event (id, object_key, happened_at, event_kind, detail) VALUES (?, ?, ?, ?, ?)', (uuid7(), key, now, kind[:40], detail[:2000]))

    def acknowledge(self, key, state, author, comment, sticky, now):
        def work(conn):
            conn.upsert('health_ack', {'object_key': key}, {'acked_state': state[:20], 'sticky': 1 if sticky else 0, 'author': author[:200],
                                                           'comment_text': (comment or '')[:2000], 'acked_at': now})
            self._event(conn, key, 'acknowledged', '%s: %s' % (author, comment or ''), now)
        self._run(work)

    def clear_acknowledgement(self, key, author, now):
        def work(conn):
            if conn.execute('DELETE FROM health_ack WHERE object_key = ?', (key,)).rowcount:
                self._event(conn, key, 'acknowledgement-removed', author, now)
        self._run(work)

    def acknowledgements(self) -> dict:
        rows = self._rows('SELECT * FROM health_ack')
        return {r['object_key']: {'state': r['acked_state'], 'sticky': bool(r['sticky']), 'author': r['author'], 'comment': r['comment_text'] or '', 'at': r['acked_at']} for r in rows}

    def add_comment(self, key, author, text, now):
        ident = uuid7()

        def work(conn):
            conn.execute('INSERT INTO health_comment (id, object_key, author, comment_text, created_at) VALUES (?, ?, ?, ?, ?)', (ident, key, author[:200], text[:4000], now))
            self._event(conn, key, 'comment', '%s: %s' % (author, text), now)
        self._run(work)
        return ident

    def delete_comment(self, ident):
        self._run(lambda conn: conn.execute('DELETE FROM health_comment WHERE id = ?', (ident,)))

    def comments(self, key=None, limit=100):
        sql = 'SELECT FIRST %d * FROM health_comment %sORDER BY created_at DESC' % (int(limit), 'WHERE object_key = ? ' if key else '')
        return [{'id': r['id'], 'key': r['object_key'], 'author': r['author'], 'text': r['comment_text'], 'at': r['created_at']} for r in self._rows(sql, (key,) if key else ())]

    def comment_counts(self) -> dict:
        return {r['object_key']: r['n'] for r in self._rows('SELECT object_key, COUNT(*) AS n FROM health_comment GROUP BY object_key')}

    def add_downtime(self, key, start, end, author, comment, include_children, now):
        ident = uuid7()

        def work(conn):
            conn.execute('INSERT INTO health_downtime (id, object_key, start_at, end_at, include_children, author, comment_text, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)',
                         (ident, key, start, end, 1 if include_children else 0, author[:200], (comment or '')[:2000], now))
            self._event(conn, key, 'downtime-scheduled', '%s: %s' % (author, comment or ''), now)
        self._run(work)
        return ident

    def cancel_downtime(self, ident, author, now):
        def work(conn):
            row = conn.execute('SELECT object_key FROM health_downtime WHERE id = ? AND cancelled_at IS NULL', (ident,)).fetchone()
            if row is None:
                return False
            conn.execute('UPDATE health_downtime SET cancelled_at = ? WHERE id = ?', (now, ident))
            self._event(conn, row[0], 'downtime-cancelled', author, now)
            return True
        return self._run(work)

    def downtimes(self, now=None):
        """Downtime not cancelled: all of it, or only what is in force at ``now``."""
        rows = self._rows('SELECT * FROM health_downtime WHERE cancelled_at IS NULL ORDER BY start_at')
        return [{'id': r['id'], 'key': r['object_key'], 'start': r['start_at'], 'end': r['end_at'], 'children': bool(r['include_children']), 'author': r['author'], 'comment': r['comment_text'] or ''}
                for r in rows if now is None or (r['start_at'] <= now < r['end_at'])]

    def log_notifications(self, items):
        """``items``: ``(key, now, state_name, [decision, ...], delivery)``; one row per contact."""
        def work(conn):
            for key, now, state_name, decisions, delivery in items:
                for d in decisions:
                    conn.execute('INSERT INTO health_notification (id, object_key, happened_at, kind, state_name, contact, outcome, reason, delivery) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)',
                                 (uuid7(), key, now, d['kind'], state_name, d['contact'][:200], d['outcome'], d['reason'][:400], (d.get('delivery') or delivery)[:200] if d['outcome'] == 'decided' else ''))
        self._run(work)

    def last_notifications(self):
        """The latest notice that was decided for each object: ``{key: {'at', 'kind'}}``."""
        rows = self._rows("SELECT object_key, MAX(happened_at) AS last_at FROM health_notification WHERE outcome = 'decided' GROUP BY object_key")
        out = {}
        for r in rows:
            found = self._rows("SELECT FIRST 1 kind FROM health_notification WHERE object_key = ? AND outcome = 'decided' AND happened_at = ?", (r['object_key'], r['last_at']))
            out[r['object_key']] = {'at': r['last_at'], 'kind': found[0]['kind'] if found else ''}
        return out

    def notice_number(self, key):
        """How many problem notices were decided for this object since it last recovered (escalations count from this)."""
        rows = self._rows("SELECT kind, happened_at FROM health_notification WHERE object_key = ? AND outcome = 'decided' AND kind IN ('problem', 'reminder', 'recovery') ORDER BY happened_at DESC", (key,))
        times = set()
        for r in rows:
            if r['kind'] == 'recovery':
                break
            times.add(r['happened_at'])
        return len(times)

    def notifications(self, limit=200, key=None):
        sql = 'SELECT FIRST %d * FROM health_notification ' % int(limit) + ('WHERE object_key = ? ' if key else '') + 'ORDER BY happened_at DESC, id DESC'
        return [{'id': r['id'], 'key': r['object_key'], 'at': r['happened_at'], 'kind': r['kind'], 'state': r['state_name'], 'contact': r['contact'], 'outcome': r['outcome'],
                 'reason': r['reason'] or '', 'delivery': r['delivery'] or ''} for r in self._rows(sql, (key,) if key else ())]

    def set_switch(self, key, name, value, author, now):
        """Switch a feature on or off for one object, or for all (``key`` is ``*``). ``None`` takes the override away. State, not configuration (HR-D30): kept over a restart, never exported."""
        def work(conn):
            conn.execute('DELETE FROM health_switch WHERE object_key = ? AND switch_name = ?', (key, name))
            if value is not None:
                conn.execute('INSERT INTO health_switch (object_key, switch_name, switch_on, set_by, set_at) VALUES (?, ?, ?, ?, ?)', (key, name, 1 if value else 0, author[:200], now))
            self._event(conn, key if key != '*' else 'engine', 'switch', '%s %s by %s' % (name, 'default' if value is None else ('on' if value else 'off'), author), now)
        self._run(work)

    def switches(self):
        """``{object key or '*': {switch name: bool}}``."""
        out = {}
        for r in self._rows('SELECT * FROM health_switch'):
            out.setdefault(r['object_key'], {})[r['switch_name']] = bool(r['switch_on'])
        return out

    # -- containment (HR-ORG) ---------------------------------------------------------------------------------------------

    def levels(self):
        return [r['level_name'] for r in self._rows('SELECT * FROM health_level ORDER BY depth')]

    def set_levels(self, names):
        def work(conn):
            conn.execute('DELETE FROM health_level')
            for depth, name in enumerate(names):
                conn.execute('INSERT INTO health_level (depth, level_name) VALUES (?, ?)', (depth, name[:100]))
        self._run(work)

    def places(self):
        return [{'id': r['id'], 'parent': r['parent_id'], 'name': r['place_name'], 'sort': r['sort_no']} for r in self._rows('SELECT * FROM health_place ORDER BY sort_no, place_name')]

    def add_place(self, name, parent):
        ident = uuid7()

        def work(conn):
            row = conn.execute('SELECT MAX(sort_no) FROM health_place').fetchone()
            conn.execute('INSERT INTO health_place (id, parent_id, place_name, sort_no) VALUES (?, ?, ?, ?)', (ident, parent, name[:200], (row[0] if row and row[0] is not None else -1) + 1))
        self._run(work)
        return ident

    def update_place(self, ident, name=None, parent=False):
        """Rename, and/or move under ``parent`` (``None`` for the top); ``parent=False`` leaves the parent alone."""
        def work(conn):
            if name is not None:
                conn.execute('UPDATE health_place SET place_name = ? WHERE id = ?', (name[:200], ident))
            if parent is not False:
                conn.execute('UPDATE health_place SET parent_id = ? WHERE id = ?', (parent, ident))
        self._run(work)

    def delete_place(self, ident):
        """Remove a place; what was placed in it becomes unplaced."""
        def work(conn):
            conn.execute('DELETE FROM health_placement WHERE place_id = ?', (ident,))
            conn.execute('DELETE FROM health_place WHERE id = ?', (ident,))
        self._run(work)

    def placements(self):
        return {r['object_key']: r['place_id'] for r in self._rows('SELECT * FROM health_placement')}

    def place_objects(self, place, keys):
        """Put these objects in a place (``place`` None takes them out of any place)."""
        def work(conn):
            for key in keys:
                conn.execute('DELETE FROM health_placement WHERE object_key = ?', (key,))
                if place:
                    conn.execute('INSERT INTO health_placement (object_key, place_id) VALUES (?, ?)', (key, place))
        self._run(work)

    def request_checks(self, keys, author, now):
        def work(conn):
            for key in keys:
                conn.upsert('health_force', {'object_key': key}, {'requested_by': author[:200], 'requested_at': now})
        self._run(work)

    # -- passive results and flexible downtime ------------------------------------------------------------------------------------

    def add_passive(self, key, state_name, output, source, now):
        ident = uuid7()
        self._run(lambda conn: conn.execute('INSERT INTO health_passive (id, object_key, state_name, output_text, source, received_at) VALUES (?, ?, ?, ?, ?, ?)',
                                            (ident, key, state_name, (output or '')[:4000], source[:200], now)))
        return ident

    def take_passive(self):
        """Passive results waiting, oldest first, forgotten once taken: ``[(key, state_name, output, source, received_at)]``."""
        def work(conn):
            rows = conn.execute('SELECT object_key, state_name, output_text, source, received_at FROM health_passive ORDER BY received_at').fetchall()
            if rows:
                conn.execute('DELETE FROM health_passive')
            return [tuple(r) for r in rows]
        return self._run(work)

    def add_flexible_downtime(self, key, start, end, duration, author, comment, include_children, now):
        ident = uuid7()

        def work(conn):
            conn.execute('INSERT INTO health_flexdown (id, object_key, window_start, window_end, duration, include_children, author, comment_text, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)',
                         (ident, key, start, end, duration, 1 if include_children else 0, author[:200], (comment or '')[:2000], now))
            self._event(conn, key, 'downtime-scheduled', '%s: flexible, %d minutes within the window. %s' % (author, duration // 60, comment or ''), now)
        self._run(work)
        return ident

    def flexible_downtimes(self, waiting_only=True):
        rows = self._rows('SELECT * FROM health_flexdown WHERE cancelled_at IS NULL ORDER BY window_start')
        return [{'id': r['id'], 'key': r['object_key'], 'start': r['window_start'], 'end': r['window_end'], 'duration': r['duration'], 'children': bool(r['include_children']),
                 'author': r['author'], 'comment': r['comment_text'] or '', 'triggered_at': r['triggered_at'], 'flexible': True}
                for r in rows if not (waiting_only and r['triggered_at'] is not None)]

    def start_flexible(self, ident, now):
        """A flexible downtime's problem has begun: it becomes ordinary downtime for its duration, from ``now``."""
        def work(conn):
            row = conn.execute('SELECT object_key, duration, include_children, author, comment_text, window_end FROM health_flexdown WHERE id = ? AND triggered_at IS NULL AND cancelled_at IS NULL', (ident,)).fetchone()
            if row is None:
                return None
            conn.execute('UPDATE health_flexdown SET triggered_at = ? WHERE id = ?', (now, ident))
            made = uuid7()
            conn.execute('INSERT INTO health_downtime (id, object_key, start_at, end_at, include_children, author, comment_text, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)',
                         (made, row[0], now, now + row[1], row[2], row[3][:200], row[4], now))
            self._event(conn, row[0], 'downtime-started', 'flexible downtime started by the problem (%s)' % row[3], now)
            return made
        return self._run(work)

    def cancel_flexible(self, ident, author, now):
        def work(conn):
            row = conn.execute('SELECT object_key FROM health_flexdown WHERE id = ? AND cancelled_at IS NULL AND triggered_at IS NULL', (ident,)).fetchone()
            if row is None:
                return False
            conn.execute('UPDATE health_flexdown SET cancelled_at = ? WHERE id = ?', (now, ident))
            self._event(conn, row[0], 'downtime-cancelled', author, now)
            return True
        return self._run(work)

    def take_check_requests(self):
        """The objects whose check was asked for, forgotten once taken."""
        def work(conn):
            keys = [r[0] for r in conn.execute('SELECT object_key FROM health_force').fetchall()]
            if keys:
                conn.execute('DELETE FROM health_force')
            return keys
        return self._run(work)

    def prune(self, now: float, retention: dict | None = None):
        days = {**RETENTION_DAYS, **(retention or {})}

        def work(conn):
            for table in ('health_result', 'health_run_log'):
                conn.execute('DELETE FROM %s WHERE happened_at < ?' % table, (now - days['full'] * 86400,))
            for span in SPANS:
                conn.execute('DELETE FROM health_rollup WHERE bucket_span = ? AND bucket_start < ?', (span, int(now - days[span] * 86400)))
            conn.execute('DELETE FROM health_event WHERE happened_at < ?', (now - days['day'] * 86400,))
        self._run(work)
