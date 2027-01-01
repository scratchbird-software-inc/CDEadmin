##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""The Firebird dashboards: one database, one server with its registered databases, and all registered servers."""

from .panels import at, bound, fresh, hexed, panel, text, word

COUNTERS = {
    'io': ('page_reads', 'page_writes', 'page_fetches', 'page_marks'),
    'records': ('record_seq_reads', 'record_idx_reads', 'record_inserts', 'record_updates', 'record_deletes', 'record_backouts', 'record_purges',
                'record_expunges', 'record_locks', 'record_waits', 'record_conflicts', 'backversion_reads', 'fragment_reads', 'record_rpt_reads',
                'record_imgc'),
    'memory': ('memory_used', 'memory_allocated', 'max_memory_used', 'max_memory_allocated')}
GROUPS = (
    ('database', 'Database identity', '', (
        ('database_name', 'Database'), ('guid', 'GUID'), ('file_id', 'File identity'), ('owner', 'Owner'), ('ods_major', 'ODS major'),
        ('ods_minor', 'ODS minor'), ('page_size', 'Page size (bytes)'), ('sql_dialect', 'SQL dialect'), ('read_only', 'Read only (native flag)'),
        ('forced_writes', 'Forced writes (native flag)'))),
    ('attachments', 'Visible attachments — collector separated', 'attachments', (
        ('visible_total', 'Visible total'), ('user', 'User attachments'), ('collector', 'Collector'), ('system', 'System'),
        ('active_user', 'Active users'), ('idle_user', 'Idle users'))),
    ('transactions', 'Visible transactions — collector excluded', '', (
        ('visible_total', 'Transactions'), ('active', 'Active'), ('read_only', 'Read only'), ('oldest_age_seconds', 'Oldest age (seconds)'))))
COUNTER_PANELS = (('io', 'Database I/O', 'pages'), ('records', 'Database record operations — not committed changes', 'operations'),
                  ('memory', 'Database memory — not host RAM', 'bytes'))
STORAGE = (('Allocated space', 'allocated_bytes', 'bytes (not filesystem size)'), ('Configured page cache', 'configured_cache_bytes', 'bytes'),
           ('Next minus OIT', 'next_minus_oit', 'transaction numbers'), ('Next minus OAT', 'next_minus_oat', 'transaction numbers'),
           ('Next minus OST', 'next_minus_ost', 'transaction numbers'))
METRICS = ('allocated_bytes', 'memory_used', 'user_attachments', 'oldest_age_seconds', 'crypt_state', 'replica_mode', 'page_reads_per_second',
           'page_writes_per_second')
FLEET_METRICS = (
    ('Allocated bytes', 'allocated_bytes', 'bytes'), ('Database memory used', 'memory_used', 'bytes, not server RSS'),
    ('User attachments', 'user_attachments', 'visible, collector excluded'), ('Oldest transaction age', 'oldest_age_seconds', 'seconds'),
    ('Page reads', 'page_reads_per_second', 'pages per second'), ('Page writes', 'page_writes_per_second', 'pages per second'))
TOTALS = ('allocated_bytes', 'memory_used', 'user_attachments', 'page_reads_per_second', 'page_writes_per_second')
WIRE = ('encrypted', 'unencrypted', 'wire_unknown', 'local', 'transport_unknown', 'observed_databases', 'identified_databases')


def _spaced(name):
    return name.replace('_', ' ')


def _findings(database, prefix):
    for item in database.get('findings') or []:
        limit = item.get('threshold')
        yield bound(f"{prefix}_finding_{hexed(item.get('code'))}", item.get('reason'), item.get('value'),
                    f"Threshold: {'not applicable' if limit is None else text(limit)}; observed: {item.get('observed_at') or 'unknown'}")


def dashboard(snapshot, scope):
    last, current = at(snapshot, 'samples', -1), fresh(snapshot)
    sample = last if current and at(last, 'status') in ('available', 'partial') else None

    def values(name, *path):
        group = at(sample, 'groups', name)
        return at(group, 'values', *path) if at(group, 'status') == 'available' else None

    panels = [panel('status', 'Observation and availability', [
        ('Collection', at(snapshot, 'state') or 'Unknown'), ('Latest probe', at(last, 'status') or 'Not sampled'),
        ('Observed at', at(last, 'ended_at'), 'UTC'), ('Last successful observation', at(last, 'last_success_at'), 'UTC'),
        ('Visibility', at(sample, 'coverage')), ('Heartbeat', at(snapshot, 'heartbeat', 'status') or 'Disabled'),
        ('Heartbeat age', at(snapshot, 'heartbeat', 'age_seconds'), 'seconds'), ('History', 'Volatile process buffer'),
        ('Sample age', at(snapshot, 'sample_age_seconds'), 'seconds'), ('Freshness', 'Current' if current else 'No current observation')])]
    if scope == 'server':
        attached = values('attached_databases')
        panels.append(panel('server', 'Service manager', [
            ('Version', values('version')), ('Architecture', values('architecture')), ('Service manager version', values('manager_version')),
            ('Capabilities', values('capabilities'), 'native bitmask'), ('Database attachments', values('connection_count'), 'attachments'),
            ('Attached databases', attached and ', '.join(attached), 'visible attached files')]))
        return panels + _databases(snapshot)
    for name, title, unit, fields in GROUPS:
        panels.append(panel(name, title, [(label, values(name, key), unit) for key, label in fields]))
    rates = at(sample, 'rates', 'per_second') if at(sample, 'rates', 'status') == 'available' else None
    for name, title, unit in COUNTER_PANELS:
        panels.append(panel(name, title, [(_spaced(key), values(name, key), unit, at(rates, f'{name}.{key}')) for key in COUNTERS[name]]))
    panels.append(panel('storage', 'Allocation and transaction distances', [(label, at(sample, 'derived', key), unit) for label, key, unit in STORAGE]))
    state = values('protection_details', 'rows', 0)
    panels.append(panel('protection', 'Native protection and compiled inventory', [
        ('Backup state', at(state, 'backup_state'), 'native state, not backup verification'), ('Encryption state', at(state, 'crypt_state'), 'native state'),
        ('Encryption page', at(state, 'crypt_page'), 'progress marker, not percent complete'),
        ('Replica mode', at(state, 'replica_mode'), 'native mode, not replication lag'),
        ('Visible compiled statements', values('compiled_counts', 'rows', 0, 'count'), 'compiled objects'),
        ('Newest visible physical backup', values('backup_details', 'rows', 0, 'timestamp'), 'native history, not gbak history'),
        ('Backup inventory observed at', at(sample, 'groups', 'backup_details', 'observed_at'), 'cached inventory observation')]))
    return panels


def _databases(snapshot):
    found = []
    for item in at(snapshot, 'databases') or []:
        name = f"database_{hexed(item.get('target_id'))}"
        found.append(panel(name, word(item, 'name'), [
            ('Status', item.get('status')), ('Coverage', item.get('coverage'), 'native visibility'), ('Observed at', item.get('observed_at'), 'UTC'),
            ('Sample age', item.get('sample_age_seconds'), 'seconds'), ('Rate observation time', at(item, 'rate_window', 'ended_at'), 'UTC'),
            ('Rate interval', at(item, 'rate_window', 'elapsed_seconds'), 'seconds'),
            *((_spaced(key), at(item, 'metrics', key), 'native database observation') for key in METRICS), *_findings(item, name)]))
    return found or [panel('empty', 'Registered databases', [
        ('No registered database observations', None, 'No collector is started by this view')])]


def fleet(snapshot):
    panels = [panel('inventory', 'Owner registrations — this process', [
        ('Registered native endpoints', at(snapshot, 'registered_endpoints'), 'registrations'),
        *((key, at(snapshot, 'status_counts', key), 'endpoints') for key in ('reachable', 'failed', 'unknown', 'permission-limited', 'stale')),
        ('Inventory basis', 'Registered targets and visible attached files are separate inventories'), ('History', 'Volatile process buffer')])]
    for server in at(snapshot, 'servers') or []:
        number, title = text(server['server_id']), word(server, 'name')
        attached = server.get('attached_databases')
        panels.append(panel(f'server_{number}', title, [
            ('Observation', server.get('status')), ('Collection', server.get('collection_state')), ('Sample age', server.get('sample_age_seconds'), 'seconds'),
            ('Observed at', server.get('observed_at'), 'UTC'), ('Version', server.get('version')), ('Architecture', server.get('architecture')),
            ('Known database targets', server.get('known_databases'), 'registrations'),
            ('Monitored database targets', server.get('monitored_databases'), 'collectors'),
            ('Attached files', None if attached is None else ', '.join(attached), 'service-visible only')]))
        for item in server.get('databases') or []:
            name = f"fleetdb_{number}_{hexed(item.get('target_id'))}"
            panels.append(panel(name, f"{title} / {word(item, 'name')}", [
                ('Status', item.get('status')), ('Coverage', item.get('coverage'), 'native visibility'),
                ('Sample age', item.get('sample_age_seconds'), 'seconds'),
                *((label, at(item, 'metrics', key), unit) for label, key, unit in FLEET_METRICS),
                ('Rate observation time', at(item, 'rate_window', 'ended_at'), 'UTC'),
                ('Rate interval', at(item, 'rate_window', 'elapsed_seconds'), 'seconds'), ('Encryption state', at(item, 'metrics', 'crypt_state'), 'native flag'),
                ('Replica mode', at(item, 'metrics', 'replica_mode'), 'native flag, not replication lag'), *_findings(item, name)]))
        total = server.get('aggregate') or {}
        rows = [('Identified databases', total.get('identified_databases'), 'GUID and file ID within this endpoint'),
                ('Alias registrations', total.get('alias_targets'), 'excluded from sums'),
                ('Unidentified registrations', total.get('unidentified_targets'), 'excluded from sums')]
        for key in TOTALS:
            metric = at(total, 'metrics', key) or {}
            rows.append((_spaced(key), metric.get('value'), f"{word(metric, 'observed_databases')}/{word(metric, 'identified_databases')} identified "
                         f"databases observed; {metric.get('status') or 'availability not reported'}"))
        rows += [(f'Wire coverage: {_spaced(key)}', at(total, 'wire_security', key), 'visible user attachments; local and unknown kept separate')
                 for key in WIRE]
        rows += [(f'Database encryption native state {key}', at(total, 'database_encryption', key), 'identified databases, not all registered targets')
                 for key in ('0', '1', '2', '3', 'unknown')]
        panels.append(panel(f'aggregate_{number}', f'{title} / observed database totals', rows))
    return panels
