##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""The PostgreSQL dashboards: a database, a server, all registered servers, and the native statistics families."""

from .panels import at, fresh, hexed, panel, text, word

COUNTERS = (
    ('xact_commit', 'Commits', 'transactions'), ('xact_rollback', 'Rollbacks', 'transactions'), ('blks_read', 'Blocks read', 'blocks'),
    ('blks_hit', 'Buffer hits', 'PostgreSQL buffers, not OS cache'), ('tup_returned', 'Tuples returned', 'tuples'),
    ('tup_fetched', 'Tuples fetched', 'tuples'), ('tup_inserted', 'Tuples inserted', 'tuples'), ('tup_updated', 'Tuples updated', 'tuples'),
    ('tup_deleted', 'Tuples deleted', 'tuples'), ('temp_files', 'Temporary files', 'files'), ('temp_bytes', 'Temporary bytes', 'bytes'),
    ('deadlocks', 'Deadlocks', 'deadlocks'))
ACTIVITY = (('visible_backends', 'Visible backends'), ('active', 'Active'), ('idle_in_transaction', 'Idle in transaction'),
            ('aborted', 'Idle in aborted transaction'), ('lock_waiters', 'Lock waiters'), ('restricted_or_unavailable', 'Unknown or restricted state'))
NATIVE = 'scratchrobin.postgresql.native_statistics'
NATIVE_ROWS = 10


def _name(value):
    return hexed('' if value is None else value) or '00'


def _sample(snapshot, scope):
    last = at(snapshot, 'samples', -1)
    return last if (fresh(snapshot) and at(last, 'transaction_completed') is True and last.get('scope') == scope and
                    last.get('status') in ('available', 'partial')) else None


def fleet(snapshot):
    panels = [panel('inventory', 'PostgreSQL owner registrations', [
        ('Registered servers', at(snapshot, 'registered_endpoints'), 'Registrations, not discovered cluster members'),
        ('Database inventory', 'Configured collectors, not the complete database catalog'), ('History', 'Volatile process buffer')])]

    def observe(name, title, current, scope):
        sample = _sample(current, scope)
        panels.append(panel(name, title, [
            ('Collection', at(current, 'state') or 'Unknown'), ('Latest probe', at(current, 'samples', -1, 'status') or 'Not sampled'),
            ('Freshness', 'Current' if sample else 'No current observation'), ('Sample age', at(current, 'sample_age_seconds'), 'seconds'),
            ('Heartbeat', at(current, 'heartbeat', 'status') or 'Disabled'), ('Connection database', at(sample, 'identity', 'database')),
            ('Statistics visibility', at(sample, 'identity', 'statistics_visibility')),
            ('Recovery mode', at(sample, 'identity', 'in_recovery'), 'Does not prove replication freshness'),
            ('Postmaster started', at(sample, 'identity', 'postmaster_started_at'), 'UTC')]))

    for server in at(snapshot, 'servers') or []:
        number, title = text(server['server_id']), word(server, 'name')
        observe(f"server_{number}_{_name(server.get('name'))}", title, server.get('snapshot'), 'server')
        for item in server.get('databases') or []:
            observe(f"fleetdb_{number}_{_name(item.get('target_id'))}_{_name(item.get('name'))}", f"{title} / {word(item, 'name')}",
                    item.get('snapshot'), 'database')
    return panels


def dashboard(snapshot, scope):
    last, sample = at(snapshot, 'samples', -1), _sample(snapshot, scope)
    groups = at(sample, 'groups') or {}

    def rows(name):
        return (at(groups, name, 'rows') or []) if at(groups, name, 'status') == 'available' else []

    def coverage(name):
        group = groups.get(name)
        return [('Source', at(group, 'status') or 'Unavailable', at(group, 'scope') or ''), ('Visibility', at(group, 'visibility')),
                ('Truncated', at(group, 'truncated'), 'Limited groups are not complete inventories')]

    panels = [panel('status', 'Observation and availability', [
        ('Collection', at(snapshot, 'state') or 'Unknown'), ('Latest probe', at(last, 'status') or 'Not sampled'),
        ('Observed at', at(last, 'ended_at'), 'UTC'), ('Last successful observation', at(last, 'last_success_at'), 'UTC'),
        ('Freshness', 'Current' if sample else 'No current observation'), ('Sample age', at(snapshot, 'sample_age_seconds'), 'seconds'),
        ('Heartbeat', at(snapshot, 'heartbeat', 'status') or 'Disabled'), ('Heartbeat age', at(snapshot, 'heartbeat', 'age_seconds'), 'seconds'),
        ('History', 'Volatile process buffer'), ('Connection database', at(sample, 'identity', 'database')),
        ('Statistics visibility', at(sample, 'identity', 'statistics_visibility')),
        ('Postmaster started', at(sample, 'identity', 'postmaster_started_at'), 'UTC'),
        ('Recovery mode', at(sample, 'identity', 'in_recovery'), 'Not a replication freshness test')]),
        panel('databases', 'Database statistics coverage', coverage('database'))]
    for row in rows('database'):
        rates = row.get('rates_per_second') if row.get('rate_state') == 'available' else None
        panels.append(panel(f"database_{word(row, 'datid')}_{_name(row.get('datname'))}", word(row, 'datname'), [
            ('Database OID', row.get('datid')), ('Connected backends', row.get('numbackends'), 'Includes this collector'),
            ('Statistics reset', row.get('stats_reset'), 'UTC'), ('Rate baseline', row.get('rate_state')),
            *((label, row.get(key), unit, at(rates, key)) for key, label, unit in COUNTERS)]))
    activity = at(rows('activity'), 0)
    panels.append(panel('activity', 'Activity — collector excluded', [
        *coverage('activity'), *((label, at(activity, key), 'backends') for key, label in ACTIVITY),
        ('Oldest visible transaction', at(activity, 'oldest_transaction_seconds'), 'seconds')]))
    panels.append(panel('locks', 'Locks — collector excluded', coverage('locks')))
    for row in rows('locks'):
        kind, mode = word(row, 'locktype'), word(row, 'mode')
        panels.append(panel(f"lock_{_name(kind + '/' + mode + '/' + word(row, 'granted'))}", 'Lock observation', [
            (f"{kind} / {mode} / {'granted' if row.get('granted') else 'waiting'}", row.get('count'), 'locks')]))
    if scope == 'database':
        panels.append(panel('tables', 'Table maintenance coverage', coverage('tables')))
        for row in rows('tables'):
            title = f"{word(row, 'schemaname')}.{word(row, 'relname')}"
            work = [cells for name in ('vacuum', 'autovacuum', 'analyze', 'autoanalyze') for cells in (
                (f'Last {name}', row.get(f'last_{name}'), 'UTC'), (f'{name} count', row.get(f'{name}_count'), 'operations'))]
            panels.append(panel(f"table_{word(row, 'relid')}_{_name(title)}", title, [
                ('Relation OID', row.get('relid')), ('Live tuples', row.get('n_live_tup'), 'Estimate, not exact count'),
                ('Dead tuples', row.get('n_dead_tup'), 'Estimate, not exact count'),
                ('Changes since analyze', row.get('n_mod_since_analyze'), 'Estimate'), *work]))
    panels.append(panel('replication', 'Replication — server scope', [
        *coverage('replication'), ('Interpretation', 'Availability does not prove replication freshness')]))
    for row in rows('replication'):
        panels.append(panel(f"replica_{word(row, 'pid')}_{_name(row.get('application_name'))}", word(row, 'application_name'), [
            ('Sender PID', row.get('pid')), ('State', row.get('state')), ('Synchronous state', row.get('sync_state')),
            *((key, row.get(key), 'Native position') for key in ('sent_lsn', 'write_lsn', 'flush_lsn', 'replay_lsn')),
            *((key, row.get(key), 'Native interval; NULL is unknown') for key in ('write_lag', 'flush_lag', 'replay_lag'))]))
    panels.append(panel('io', 'I/O — server scope', coverage('io')))
    for row in rows('io'):
        parts = [word(row, key) for key in ('backend_type', 'object', 'context')]
        panels.append(panel(f"io_{_name('/'.join(parts))}", ' / '.join(parts), [
            *((key, row.get(key), 'Native cumulative counter') for key in ('reads', 'writes', 'hits', 'evictions', 'fsyncs')),
            ('Bytes read', row.get('read_bytes'), 'bytes'), ('Bytes written', row.get('write_bytes'), 'bytes'),
            ('Statistics reset', row.get('stats_reset'), 'UTC')]))
    panels.append(panel('settings', 'Settings — collector connection', [
        *coverage('settings'), ('Observed at', at(groups, 'settings', 'observed_at'), 'UTC; metadata sampling interval')]))
    return panels + [panel(f"setting_{_name(row.get('name'))}", 'Collector setting', [
        (row.get('name'), row.get('setting'), row.get('unit') or 'Native setting')]) for row in rows('settings')]


def native_statistics(snapshot, scope):
    """The native statistics families of the current sample, if it has them."""
    found = at(_sample(snapshot, scope), 'groups', 'native_metrics')
    return found if at(found, 'schema') == 'postgresql-native-metric-families@1' else None


def _native_rows(frame):
    rows = at(frame, 'rows') if at(frame, 'status') in ('available', 'partial') else None
    return rows if isinstance(rows, list) else []


def native_pages(frame):
    return max(1, -(-len(_native_rows(frame)) // NATIVE_ROWS))


def native(snapshot, scope, source, page=0):
    """One page of one family, a panel for every row."""
    collected = native_statistics(snapshot, scope)
    frame = at(collected, 'sources', source)
    pages, columns = native_pages(frame), at(frame, 'columns') or []
    page = page if 0 <= page < pages else 0
    panels = [panel('native_status', 'Native PostgreSQL statistics coverage', [
        ('Source', source or 'No source selected'), ('Status', at(frame, 'status') or 'No current collected sample'),
        ('Native scope', at(frame, 'scope')), ('Visibility', at(frame, 'visibility')), ('Truncated', at(frame, 'truncated')),
        ('Statistics visibility', at(collected, 'statistics_visibility')), ('Native SQLSTATE', at(frame, 'sqlstate')),
        ('Collected rows', at(frame, 'visible_row_count')), ('Row byte budget', at(collected, 'row_byte_limit'), 'bytes per sample'),
        ('Page', page + 1, f'of {pages}')])]
    kind = next((place for place, column in enumerate(columns) if column.get('name') == 'vartype'), None)
    first = page * NATIVE_ROWS
    for index, row in enumerate(_native_rows(frame)[first:first + NATIVE_ROWS]):
        cells = []
        for place, column in enumerate(columns):
            rule = column.get('redaction') or ''
            hidden = rule == 'query_or_credential_text' or (rule.startswith('string_settings_redacted') and kind is not None and at(row, kind) == 'string')
            cells.append((column.get('name'), 'Redacted' if hidden else at(row, place), at(column, 'metric', 'unit') or column.get('value_type')))
        panels.append(panel(f'native_row_{index}', f'{source} · row {first + index + 1}', cells))
    return panels
