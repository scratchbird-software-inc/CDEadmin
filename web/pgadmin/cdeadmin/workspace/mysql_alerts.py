"""MySQL alert metrics. The rules and transitions are in ``metric_alerts``."""

from decimal import Decimal, InvalidOperation, localcontext  # noqa: F401
import time

from .metric_alerts import (AlertRule, Catalog, MetricAlerts, evidence_base, number, register,  # noqa: F401
                            rules, present as _present)


# Sources describe measurements, not a claim of complete instance visibility.
METRICS = {
    'threads_running': ('Running threads', 'threads', 'performance_schema.global_status', 'Inspect current activity and workload waits.'),
    'connection_usage_percent': ('Connection utilization', '%', 'global_status / @@max_connections', 'Inspect connections and native max_connections before changing capacity.'),
    'oldest_transaction_seconds': ('Oldest InnoDB transaction', 'seconds', 'information_schema.innodb_trx', 'Inspect active transactions and lock owners before ending a session.'),
    'lock_waits': ('InnoDB lock waits', 'waits', 'performance_schema.data_lock_waits', 'Inspect native lock wait dependencies and blocking transactions.'),
    'aborted_connects_per_second': ('Aborted connections', '/second', 'global_status.Aborted_connects interval', 'Inspect connection authentication, TLS and server diagnostics.'),
    'slow_queries_per_second': ('Slow queries', '/second', 'global_status.Slow_queries interval', 'Open workload analysis and inspect slow-log coverage and long_query_time.'),
    'temp_disk_percent': ('Disk temporary tables', '% of created temporary tables', 'global_status.Created_tmp_disk_tables / Created_tmp_tables interval', 'Inspect digest temporary work and execution plans; this counter does not cover all TempTable overflow.'),
    'buffer_pool_miss_percent': ('Buffer pool reads', '% of read requests', 'global_status.Innodb_buffer_pool_reads / Innodb_buffer_pool_read_requests interval', 'Inspect I/O waits and buffer pool configuration alongside workload.'),
        'replication_errors': ('Replication errors', 'receivers / coordinators / workers with last error', 'replication_connection_status + replication_applier_status_by_coordinator / by_worker', 'Inspect native replication channel and applier error numbers before repair.'),
    'replication_stopped': ('Stopped replication services', 'receivers / appliers', 'replication_connection_status + replication_applier_status', 'Inspect the configured channels; intentional stopped channels can be silenced.'),
    'collector_unavailable': ('Collector unavailable', '0 or 1', 'owned collector probe outcome', 'Inspect collector authentication, native errors and endpoint reachability.'),
}


def measurement(metric, sample):
    """Return a bounded evidence record. Absent/denied/reset never means zero."""
    evidence = {**evidence_base(CATALOG, metric, sample), 'server_uuid': sample.get('identity', {}).get('server_uuid')}
    def present(value, **extra):
        return _present(evidence, value, **extra)
    if metric == 'collector_unavailable':
        return present('1' if sample.get('status') == 'unavailable' else '0')
    if (sample.get('status') not in {'available', 'partial'} or not sample.get('transaction_completed') or
            not evidence['source_epoch'] or not evidence['server_uuid']):
        return evidence
    groups = sample.get('groups', {})
    def rows(name):
        group = groups.get(name, {})
        if group.get('status') != 'available' or group.get('truncated') or group.get('observation_age_seconds', 0) != 0:
            return None
        return group.get('rows', [])
    status = rows('status')
    status = {row.get('variable_name'): row.get('variable_value') for row in status} if status is not None else {}
    if metric == 'threads_running':
        return present(status.get('Threads_running'))
    if metric == 'connection_usage_percent':
        limits = rows('alert_capacity')
        connected, maximum = number(status.get('Threads_connected')), number((limits or [{}])[0].get('max_connections'))
        if connected is not None and maximum:
            with localcontext() as context:
                context.prec = 64
                return present(connected * 100 / maximum, native={'Threads_connected': str(connected), 'max_connections': str(maximum)})
    elif metric in {'oldest_transaction_seconds', 'lock_waits'}:
        native = rows('alert_transactions' if metric == 'oldest_transaction_seconds' else 'alert_locks')
        if native:
            return present(native[0].get('value'))
    elif metric.startswith('replication_'):
        receiver = rows('replication')
        worker = rows('alert_replication_workers')
        coordinator = rows('alert_replication_coordinators')
        applier = rows('alert_replication_appliers')
        if receiver is None or worker is None or applier is None or coordinator is None:
            return evidence
        if not receiver or not applier:
            return {**evidence, 'reason': 'no-observed-replication-channel'}
        selected = receiver + (worker + coordinator if metric == 'replication_errors' else applier)
        field = 'last_error_number' if metric == 'replication_errors' else 'service_state'
        if any((number(row.get(field)) is None if metric == 'replication_errors' else row.get(field) not in {'ON', 'OFF', 'CONNECTING'}) for row in selected):
            return evidence
        affected = [row for row in selected if (number(row[field]) > 0 if metric == 'replication_errors' else row[field] == 'OFF')]
        return present(len(affected), native={'channels': [{key: row[key] for key in ('channel_name', 'worker_id', field) if key in row} for row in selected]})
    else:
        rates = sample.get('rates', {})
        if rates.get('status') != 'available':
            return {**evidence, 'reason': rates.get('reason', 'counter-baseline-unavailable')}
        values = rates.get('per_second', {})
        rate = {'aborted_connects_per_second': 'Aborted_connects', 'slow_queries_per_second': 'Slow_queries'}.get(metric)
        if rate:
            return present(values.get(rate), interval_seconds=rates.get('elapsed_seconds'))
        numerator, denominator = {'temp_disk_percent': ('Created_tmp_disk_tables', 'Created_tmp_tables'),
            'buffer_pool_miss_percent': ('Innodb_buffer_pool_reads', 'Innodb_buffer_pool_read_requests')}[metric]
        top, bottom = number(values.get(numerator)), number(values.get(denominator))
        if top is not None and bottom:
            with localcontext() as context:
                context.prec = 64
                return present(top * 100 / bottom, interval_seconds=rates.get('elapsed_seconds'), native={numerator: str(top), denominator: str(bottom)})
        return {**evidence, 'reason': 'counter-gap-or-no-denominator-activity'}
    return evidence


CATALOG = register(Catalog('mysql', lambda sample: sample.get('identity', {}).get('server_uuid'), METRICS, measurement))


class MySQLAlerts(MetricAlerts):
    def __init__(self, policy, submit, *, clock=time.monotonic):
        super().__init__(policy, submit, CATALOG, clock=clock)
