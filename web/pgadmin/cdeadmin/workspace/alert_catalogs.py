"""Alert metrics for every engine except MySQL (see ``mysql_alerts``).

A metric is listed only when the engine's own collector already puts its value in
the sample. A value that is absent, denied, partial or from a counter reset is
*unavailable*; it is never zero. Embedded engines (SQLite, DuckDB) have no server
load to measure, so they offer storage metrics only.
"""
from decimal import Decimal, localcontext

from .metric_alerts import Catalog, evidence_base, number, present, register
from . import mysql_alerts  # noqa: F401  (registers MySQL)

COLLECTOR = ('Collector unavailable', '0 or 1', 'owned collector probe outcome',
             'Inspect collector authentication, native errors and endpoint reachability.')


def _group(sample, name):
    """The group's rows, or None unless it was read completely in this sample."""
    group = sample.get('groups', {}).get(name, {})
    if group.get('status') != 'available' or group.get('truncated'):
        return None
    return group.get('rows', [])


def _usable(sample):
    return sample.get('status') in {'available', 'partial'} and sample.get('transaction_completed', True) is not False


def _percent(top, bottom):
    top, bottom = number(top), number(bottom)
    if top is None or not bottom:
        return None
    with localcontext() as context:
        context.prec = 64
        return top * 100 / bottom


def _measure(catalog, reader):
    def measure(metric, sample):
        evidence = evidence_base(catalog, metric, sample)
        if metric == 'collector_unavailable':
            return present(evidence, '1' if sample.get('status') == 'unavailable' else '0')
        if not _usable(sample) or not evidence['source_epoch']:
            return evidence
        found = reader(metric, sample, evidence)
        return evidence if found is None else found
    return measure


def _identity(*path):
    def read(sample):
        value = sample
        for key in path:
            value = value.get(key, {}) if isinstance(value, dict) else {}
        return value or None
    return read


def _rate(sample, name):
    rates = sample.get('rates', {})
    if rates.get('status') != 'available':
        return None, rates.get('reason', 'counter-baseline-unavailable')
    return rates.get('per_second', {}).get(name), None


# ---- MariaDB: the status counters and settings its collector reads.
MARIADB = {
    'threads_running': ('Running threads', 'threads', 'GLOBAL_STATUS.Threads_running', 'Inspect current activity and workload waits.'),
    'connection_usage_percent': ('Connection utilization', '%', 'GLOBAL_STATUS.Threads_connected / @@max_connections', 'Inspect connections and max_connections before changing capacity.'),
    'aborted_connects_per_second': ('Aborted connections', '/second', 'GLOBAL_STATUS.Aborted_connects interval', 'Inspect authentication, TLS and server diagnostics.'),
    'slow_queries_per_second': ('Slow queries', '/second', 'GLOBAL_STATUS.Slow_queries interval', 'Open workload analysis and inspect long_query_time.'),
    'temp_disk_percent': ('Disk temporary tables', '% of created temporary tables', 'GLOBAL_STATUS.Created_tmp_disk_tables / Created_tmp_tables interval', 'Inspect temporary work and execution plans.'),
    'buffer_pool_miss_percent': ('Buffer pool reads', '% of read requests', 'GLOBAL_STATUS.Innodb_buffer_pool_reads / Innodb_buffer_pool_read_requests interval', 'Inspect I/O waits and buffer pool configuration.'),
    'collector_unavailable': COLLECTOR,
}


def _mariadb(metric, sample, evidence):
    rows = _group(sample, 'status')
    status = {row.get('variable_name'): row.get('variable_value') for row in rows} if rows is not None else {}
    if metric == 'threads_running':
        return present(evidence, status.get('Threads_running'))
    if metric == 'connection_usage_percent':
        settings = _group(sample, 'settings') or [{}]
        value = _percent(status.get('Threads_connected'), settings[0].get('max_connections'))
        return None if value is None else present(evidence, value)
    values, reason = _rate(sample, 'Aborted_connects')
    if reason:
        return {**evidence, 'reason': reason}
    rates = sample['rates']['per_second']
    if metric == 'aborted_connects_per_second':
        return present(evidence, rates.get('Aborted_connects'))
    if metric == 'slow_queries_per_second':
        return present(evidence, rates.get('Slow_queries'))
    top, bottom = {'temp_disk_percent': ('Created_tmp_disk_tables', 'Created_tmp_tables'),
        'buffer_pool_miss_percent': ('Innodb_buffer_pool_reads', 'Innodb_buffer_pool_read_requests')}[metric]
    value = _percent(rates.get(top), rates.get(bottom))
    return {**evidence, 'reason': 'counter-gap-or-no-denominator-activity'} if value is None else present(evidence, value)


# ---- PostgreSQL: the activity, database and settings groups its collector reads.
POSTGRESQL = {
    'lock_waiters': ('Sessions waiting for a lock', 'sessions', 'pg_stat_activity wait_event_type = Lock', 'Open Sessions and locks and inspect the blocking chain.'),
    'idle_in_transaction': ('Idle in transaction', 'sessions', 'pg_stat_activity state', 'Inspect long-open transactions that hold locks and block cleanup.'),
    'oldest_transaction_seconds': ('Oldest transaction', 'seconds', 'pg_stat_activity xact_start', 'Inspect the oldest transaction before it holds back vacuum.'),
    'connection_usage_percent': ('Connection utilization', '%', 'pg_stat_activity count / max_connections', 'Inspect connections and max_connections before changing capacity.'),
    'deadlocks_per_second': ('Deadlocks', '/second', 'pg_stat_database.deadlocks interval', 'Inspect the server log and the sessions that contend for the same rows.'),
    'collector_unavailable': COLLECTOR,
}


def _postgresql(metric, sample, evidence):
    activity = _group(sample, 'activity')
    if metric == 'deadlocks_per_second':
        rows = _group(sample, 'database')
        if not rows:
            return None
        total = Decimal(0)
        for row in rows:
            rate = row.get('rates_per_second')
            if row.get('rate_state') != 'available' or not rate or number(rate.get('deadlocks')) is None:
                return {**evidence, 'reason': 'counter-baseline-unavailable'}
            total += number(rate['deadlocks'])
        return present(evidence, total)
    if not activity:
        return None
    row = activity[0]
    if number(row.get('restricted_or_unavailable')):
        return {**evidence, 'reason': 'statistics-permission-limited'}
    if metric == 'connection_usage_percent':
        settings = _group(sample, 'settings') or []
        maximum = next((item.get('setting') for item in settings if item.get('name') == 'max_connections'), None)
        value = _percent(row.get('visible_backends'), maximum)
        return None if value is None else present(evidence, value)
    field = {'lock_waiters': 'lock_waiters', 'idle_in_transaction': 'idle_in_transaction',
             'oldest_transaction_seconds': 'oldest_transaction_seconds'}[metric]
    if metric == 'oldest_transaction_seconds' and row.get(field) is None:
        return present(evidence, 0)  # no open transaction: the age is genuinely zero
    return present(evidence, row.get(field))


# ---- Firebird: MON$DATABASE transaction markers and MON$RECORD_STATS counters.
FIREBIRD = {
    'oldest_active_gap': ('Oldest active transaction gap', 'transactions', 'MON$DATABASE next - oldest active', 'Find the long-running transaction that holds back garbage collection.'),
    'oldest_snapshot_gap': ('Oldest snapshot gap', 'transactions', 'MON$DATABASE next - oldest snapshot', 'Find the long-running snapshot that keeps old record versions alive.'),
    'oldest_transaction_gap': ('Oldest transaction gap', 'transactions', 'MON$DATABASE next - oldest transaction', 'Run a sweep or resolve limbo transactions.'),
    'record_waits_per_second': ('Record lock waits', '/second', 'MON$RECORD_STATS record waits interval', 'Inspect the attachments that wait on each other.'),
    'record_conflicts_per_second': ('Update conflicts', '/second', 'MON$RECORD_STATS record conflicts interval', 'Inspect concurrent updates of the same records.'),
    'collector_unavailable': COLLECTOR,
}


def _firebird(metric, sample, evidence):
    if metric.endswith('_gap'):
        value = sample.get('derived', {}).get({'oldest_active_gap': 'next_minus_oat', 'oldest_snapshot_gap': 'next_minus_ost',
                                               'oldest_transaction_gap': 'next_minus_oit'}[metric])
        return None if number(value) is None else present(evidence, value)
    value, reason = _rate(sample, 'records.' + {'record_waits_per_second': 'record_waits',
                                                'record_conflicts_per_second': 'record_conflicts'}[metric])
    if reason:
        return {**evidence, 'reason': reason}
    return None if number(value) is None else present(evidence, value)


# ---- SQLite and DuckDB: files, so storage is all there is to measure.
SQLITE = {
    'free_space_percent': ('Free pages', '% of the file', 'PRAGMA freelist_count / page_count', 'Run VACUUM to return free pages to the file system.'),
    'database_bytes': ('Database file size', 'bytes', 'file size', 'Check growth before the disk fills; VACUUM may shrink the file.'),
    'collector_unavailable': COLLECTOR,
}
DUCKDB = {
    'free_space_percent': ('Free blocks', '% of the file', 'pragma_database_size free_blocks / total_blocks', 'Free blocks are reused; a checkpoint and COPY to a new file reclaims them.'),
    'database_bytes': ('Database size', 'bytes', 'pragma_database_size total_blocks * block_size', 'Check growth before the disk fills.'),
    'collector_unavailable': COLLECTOR,
}


def _sqlite(metric, sample, evidence):
    rows = _group(sample, 'storage')
    if not rows:
        return None
    row = rows[0]
    if metric == 'database_bytes':
        return present(evidence, row.get('file_size_bytes'))
    value = _percent(row.get('freelist_pages'), row.get('page_count'))
    return None if value is None else present(evidence, value)


def _duckdb(metric, sample, evidence):
    rows = _group(sample, 'storage')
    if not rows:
        return None
    row = rows[0]
    if metric == 'database_bytes':
        blocks, size = number(row.get('total_blocks')), number(row.get('block_size'))
        return None if blocks is None or size is None else present(evidence, blocks * size)
    value = _percent(row.get('free_blocks'), row.get('total_blocks'))
    return None if value is None else present(evidence, value)


def _catalog(engine, metrics, reader, identity):
    catalog = Catalog(engine, identity, metrics, None)
    return register(Catalog(engine, identity, metrics, _measure(catalog, reader)))


# ``server_uid`` is MariaDB's native identity; a restarted or replaced server changes it.
_catalog('mariadb', MARIADB, _mariadb, _identity('identity', 'server_uid'))
_catalog('postgresql', POSTGRESQL, _postgresql, _identity('identity', 'postmaster_started_at'))
_catalog('firebird', FIREBIRD, _firebird, lambda sample: (sample.get('groups', {}).get('database', {}).get('values') or {}).get('guid'))
_catalog('sqlite', SQLITE, _sqlite, _identity('identity', 'target_id'))
_catalog('duckdb', DUCKDB, _duckdb, _identity('identity', 'target_id'))
