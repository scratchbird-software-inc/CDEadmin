##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""The MySQL and MariaDB dashboards. Row names are made from the native names, so a published layout finds its value again."""

from .panels import UNAVAILABLE, at, bound, fresh, hexed, panel, text, word, written

LABELS = {'mysql': 'MySQL', 'mariadb': 'MariaDB'}
SERVER_KEY = {'mysql': 'server_uuid', 'mariadb': 'server_uid'}
GROUPS = (('status', 'variable_name'), ('settings', None), ('storage', 'engine'), ('activity', 'processlist_id'), ('replication', 'channel_name'))
COMPONENTS = (('component_replication_applier_metrics', 'file://component_replication_applier_metrics'),
              ('component_replication_applier_worker_progress', 'file://component_replication_applier_metrics'),
              ('component_group_replication_flow_control', 'file://component_group_replication_flow_control_stats'))


def sample_of(snapshot, scope):
    last = at(snapshot, 'samples', -1)
    return last if (fresh(snapshot) and at(last, 'status') in ('available', 'partial') and last.get('transaction_completed') is True and
                    last.get('scope') == scope) else None


def _or(value, other):
    return other if value is None else value


def _rows(group):
    return (at(group, 'rows') or []) if at(group, 'status') == 'available' else []


def _flag(group, key):
    return UNAVAILABLE if group is None else text(bool(group.get(key)))


def _native(sample, scope, engine):
    for name, key in GROUPS:
        group, seen, rows = at(sample, 'groups', name), set(), []
        for row in _rows(group):
            identity = row.get(key) if key else 'settings'
            if identity is None or text(identity) in seen:
                continue
            identity = text(identity)
            seen.add(identity)
            for field, value in row.items():
                measured = name == 'status' and field == 'variable_value'
                unit = ('Native estimate; not filesystem usage' if name == 'storage' else row['unit'] if measured and row.get('unit') else group.get('scope'))
                rows.append(bound(f'{engine}_{name}_{hexed(identity)}_{hexed(field)}', f'{identity}: {field}', written(value), unit,
                                  at(sample, 'rates', 'per_second', identity) if measured else None))
        yield panel(f'native_{name}', f'{LABELS[engine]} {name}', [
            ('Source', at(group, 'status') or 'Unavailable', at(group, 'scope') or scope), ('Visibility', at(group, 'visibility')),
            ('Truncated', at(group, 'truncated')), ('Native observation time', at(group, 'observed_at')),
            ('Native observation age', at(group, 'observation_age_seconds'), 'seconds'), *rows])


def _alerts(snapshot):
    current = fresh(snapshot)
    rows = [bound('mysql_alert_summary_0', 'Policy state', 'Current collector evaluation' if current else 'Unavailable or stale'),
            bound('mysql_alert_summary_1', 'Storage', 'Volatile collection lease; administration is in collection policy')]
    for item in (at(snapshot, 'alerts', 'rules') or [])[:32]:
        rule, evidence = item['rule'], item.get('evidence')
        name = text(rule['id'])
        event = next((event for event in reversed(at(snapshot, 'alerts', 'events') or []) if event.get('rule_id') == rule['id']), None)
        metric = next((metric for metric in at(snapshot, 'alert_catalog', 'metrics') or [] if metric.get('id') == rule.get('metric')), None)
        fields = {'state': item.get('state'), 'condition': item.get('condition'), 'value': at(evidence, 'value'), 'source': at(evidence, 'source'),
                  'observed_at': at(evidence, 'observed_at'), 'action': at(metric, 'action'),
                  'delivery': _or(at(event, 'delivery', 'state'), 'No transition')}
        rows += [bound(f'mysql_alert_{hexed(name)}_{field}', f'{name}: {field}', value if current else UNAVAILABLE) for field, value in fields.items()]
    return panel('alerts', 'MySQL alert findings', rows)


def _workload(sample):
    digests = at(sample, 'groups', 'workload_digests')
    summary = [('Source', at(digests, 'status') or 'Unavailable'), ('Native timer unit', 'picoseconds'),
               ('Ranking', 'Top total latency; cumulative native counters'), ('Truncated', at(digests, 'truncated')),
               ('Observed at', at(digests, 'observed_at')), ('Observation age', at(digests, 'observation_age_seconds'), 'seconds'),
               ('Reset observation', at(sample, 'workload_reset', 'state')),
               ('Reset coverage', 'Undetected native resets remain possible; no inferred rates')]
    rows = [bound(f'mysql_workload_summary_{index}', *cells) for index, cells in enumerate(summary)]
    for index, kind in enumerate(('settings', 'consumers', 'instruments', 'epoch')):
        name = f'workload_{kind}'
        group = at(sample, 'groups', name)
        rows.append(bound(f'mysql_workload_summary_{8 + index}', name, at(group, 'status') or 'Unavailable'))
        for row in _rows(group):
            identity = 'settings' if kind == 'settings' else text(next((row[key] for key in ('name', 'family') if row.get(key) is not None),
                                                                       word(row, 'variable_name')))
            rows += [bound(f'mysql_workload_{kind}_{hexed(identity)}_{hexed(key)}', f'{name} {identity}: {key}', written(value)) for key, value in row.items()]
    for row in (at(digests, 'rows') or [])[:10]:
        schema, digest = row.get('schema_name'), row.get('digest')
        name = hexed(f"{text(_or(schema, ''))}\0{text(_or(digest, ''))}")
        rows += [bound(f'mysql_workload_digests_{name}_{hexed(key)}', f"{text(_or(schema, 'NULL'))} / {text(_or(digest, 'overflow'))}: {key}", row.get(key),
                       'picoseconds' if key == 'sum_timer_wait' else 'count') for key in ('sum_timer_wait', 'count_star', 'sum_rows_examined')]
    return panel('workload', 'MySQL workload / instrumentation coverage', rows)


def _applier_unit(key):
    return ('nanoseconds' if key.endswith(('_duration', '_sum_time')) else 'bytes' if '_bytes' in key else 'count' if key.endswith('_count') else
            'timestamp' if key == 'last_applier_start' else 'server')


def _components(sample):
    groups = [at(sample, 'groups', name) for name, _ in COMPONENTS]
    rows = [bound(f'mysql_component_summary_{index}', name, at(group, 'status') or 'Unavailable', at(group, 'component_urn') or urn)
            for index, ((name, urn), group) in enumerate(zip(COMPONENTS, groups))]
    for row in _rows(groups[0]):
        channel = text(row.get('channel_name') or 'default')
        rows += [bound(f'mysql_applier_metrics_{hexed(channel)}_{hexed(key)}', f'applier {channel}: {key}', _or(value, 'NULL'), _applier_unit(key))
                 for key, value in row.items()]
    for row in _rows(groups[1]):
        name = hexed(f"{text(_or(row.get('channel_name'), ''))}\0{text(_or(row.get('worker_id'), ''))}")
        label = f"worker {text(row.get('channel_name') or 'default')}#{word(row, 'worker_id')}"
        rows += [bound(f'mysql_applier_worker_{name}_{hexed(key)}', f'{label}: {key}', _or(value, 'NULL'), _applier_unit(key)) for key, value in row.items()]
    for row in _rows(groups[2]):
        name = row.get('variable_name')
        if name:
            unit = 'microseconds' if name.endswith('_time_sum') else 'timestamp' if name.endswith('_timestamp') else 'count'
            rows += [bound(f'mysql_gr_flow_control_{hexed(name)}_{hexed(key)}', f'{name}: {key}', _or(value, ''),
                           *((unit, at(sample, 'rates', 'per_second', name)) if key == 'variable_value' else ('server',))) for key, value in row.items()]
    return panel('component_metrics', 'MySQL component metrics', rows)


def _wsrep(sample):
    group = at(sample, 'groups', 'wsrep')
    rows = [bound(f'mariadb_wsrep_summary_{index}', *cells) for index, cells in enumerate((
        ('Source', at(group, 'status') or 'Unavailable', 'server'), ('wsrep_on', _flag(group, 'wsrep_on'), 'boolean'),
        ('Provider loaded', _flag(group, 'provider_loaded'), 'boolean'), ('Cluster state', at(group, 'cluster_state') or 'Unavailable', 'server'),
        ('Cluster metrics available', _flag(group, 'cluster_metrics_available'), 'boolean'),
        ('Observed at', at(group, 'observed_at') or 'Unavailable', 'timestamp')))]
    for row in _rows(group):
        name = row.get('variable_name')
        if name:
            rows += [bound(f'mariadb_wsrep_{hexed(name)}_{hexed(key)}', f'wsrep {name}: {key}', _or(value, ''), 'server') for key, value in row.items()]
    return panel('native_wsrep', 'MariaDB Galera / wsrep cluster state', rows)


def _engines(sample, scope):
    group = at(sample, 'groups', 'engines')
    scope = at(group, 'scope') or scope
    rows = [bound(f'mariadb_engines_summary_{index}', *cells) for index, cells in enumerate((
        ('Source', at(group, 'status') or 'Unavailable', scope), ('Visibility', at(group, 'visibility') or 'Unavailable'),
        ('Truncated', _flag(group, 'truncated')), ('Observed at', at(group, 'observed_at') or 'Unavailable'),
        ('Observation age', at(group, 'observation_age_seconds'), 'seconds')))]
    for row in _rows(group):
        name = row.get('engine')
        if name:
            rows += [bound(f'mariadb_engines_{hexed(name)}_{hexed(key)}', f'{name}: {key}', _or(value, ''),
                           'bytes' if key.endswith('_bytes') else 'tables' if key == 'tables_count' else scope) for key, value in row.items()]
    return panel('native_engines', 'MariaDB installed storage engines', rows)


def dashboard(snapshot, scope, engine):
    last, sample = at(snapshot, 'samples', -1), sample_of(snapshot, scope)
    panels = [panel('availability', f'{LABELS[engine]} observation and availability', [
        ('Collector', at(snapshot, 'state')), ('Probe', at(last, 'status')), ('Freshness', 'Current' if sample else 'No current observation'),
        ('Heartbeat', at(snapshot, 'heartbeat', 'status') or 'Disabled'), ('Sample age', at(snapshot, 'sample_age_seconds'), 'seconds'),
        ('Observed at', at(last, 'ended_at')), ('History', 'Volatile process window'),
        ('Native server identity', at(sample, 'identity', SERVER_KEY[engine])), ('Database', at(sample, 'identity', 'database_name'))]),
        *_native(sample, scope, engine)]
    return panels + ([_alerts(snapshot), _workload(sample), _components(sample)] if engine == 'mysql' else [_wsrep(sample), _engines(sample, scope)])
