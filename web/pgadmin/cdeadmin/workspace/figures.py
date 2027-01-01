##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Small drawings of measured data: rankings, trends, lists, maps. The browser names a figure and passes the data it already shows; the choosing, sorting,
counting and writing are done here, and the answer is a notation workspace that the host draws.

A figure reads nothing and changes nothing. What it draws is only what the person sent."""

from decimal import Decimal
import math
import re

from ..ddn_render.data_surfaces import json_text
from . import ddn_source as ddn
from .monitoring_dashboards.panels import at, files as panel_files, panel, text, word
from .mysql_spatial_service import _map

# What the lists of the screens offer. The same names are in the browser; tools/tests/test_figures.py compares the two.
ACTIVITY = {
    'findings': ('Policy attention findings', (
        'code', 'severity', 'reason', 'value', 'threshold', 'observed_at',
    )),
    'attachment_details': ('Attachments', (
        'attachment_id', 'user', 'role', 'remote_protocol', 'remote_address', 'timestamp', 'state', 'system_flag',
    )),
    'transaction_details': ('Transactions', (
        'transaction_id', 'attachment_id', 'timestamp', 'state', 'isolation_mode', 'read_only', 'lock_timeout', 'auto_commit', 'auto_undo',
    )),
    'statement_details': ('Statements', (
        'statement_id', 'attachment_id', 'transaction_id', 'timestamp', 'state', 'statement_timeout', 'compiled_statement_id',
    )),
    'compiled_details': ('Compiled statement identities', (
        'compiled_statement_id', 'object_name', 'object_type', 'package_name', 'stat_id',
    )),
    'compiled_counts': ('Visible compiled statement count', (
        'count',
    )),
    'wire_counts': ('Visible wire encryption coverage', (
        'transport', 'encrypted', 'count',
    )),
    'protection_details': ('Backup, encryption and replica state', (
        'crypt_state', 'crypt_page', 'replica_mode', 'backup_state', 'sec_database',
    )),
    'role_details': ('Visible roles', (
        'role_name', 'owner_name', 'system_flag',
    )),
    'crypt_identity': ('Native encryption plugin and key names', (
        'plugin_name', 'key_name',
    )),
    'creator_details': ('Visible database creators', (
        'user', 'user_type',
    )),
    'global_mapping_details': ('Visible global authentication mappings', (
        'map_name', 'map_using', 'map_plugin', 'map_db', 'map_from_type', 'map_from', 'map_to_type', 'map_to',
    )),
    'grant_details': ('Visible grants', (
        'user', 'grantor', 'privilege', 'grant_option', 'relation_name', 'field_name', 'user_type', 'object_type',
    )),
    'mapping_details': ('Local authentication mappings', (
        'map_name', 'map_using', 'map_plugin', 'map_db', 'map_from_type', 'map_from', 'map_to_type', 'map_to',
    )),
    'client_details': ('Client transport', (
        'attachment_id', 'remote_protocol', 'auth_method', 'wire_encrypted', 'wire_compressed', 'wire_crypt_plugin', 'client_version',
        'remote_version',
    )),
    'file_details': ('Secondary files and shadows', (
        'file_name', 'file_sequence', 'file_start', 'file_length', 'file_flags', 'shadow_number',
    )),
    'page_inventory': ('Native allocated page inventory', (
        'pages_used', 'pages_free',
    )),
    'backup_details': ('Native physical backup history', (
        'backup_id', 'timestamp', 'backup_level', 'guid', 'scn', 'file_name',
    )),
    'publication_details': ('Publications', (
        'publication_name', 'owner_name', 'system_flag', 'active_flag', 'auto_enable',
    )),
    'publication_table_details': ('Publication tables', (
        'publication_name', 'table_name',
    )),
    'security_counts': ('Visible security inventory', (
        'kind', 'count',
    )),
    'user_counts': ('Visible user plugin counts', (
        'plugin', 'active', 'admin', 'count',
    )),
    'schema_counts': ('Table and view counts', (
        'kind', 'system_flag', 'count',
    )),
    'schema_health': ('Schema health observations', (
        'kind', 'name', 'condition',
    )),
    'configuration_details': ('Effective operational configuration', (
        'config_name', 'config_value', 'config_default', 'config_is_set', 'config_source',
    )),
    'table_details': ('Table record activity (name order)', (
        'table_name', 'record_stat_id', 'rate_status', 'rate_gap_reason', 'record_seq_reads_per_second', 'record_idx_reads_per_second',
        'record_inserts_per_second', 'record_updates_per_second', 'record_deletes_per_second', 'record_backouts_per_second',
        'record_purges_per_second', 'record_expunges_per_second', 'record_waits_per_second', 'record_conflicts_per_second',
        'backversion_reads_per_second',
    )),
}
RANKING = {
    'table_details': (
        'record_seq_reads_per_second', 'record_idx_reads_per_second', 'record_inserts_per_second', 'record_updates_per_second',
        'record_deletes_per_second', 'record_waits_per_second', 'record_conflicts_per_second', 'backversion_reads_per_second',
    ),
    'schema_counts': (
        'count',
    ),
    'user_counts': (
        'count',
    ),
    'wire_counts': (
        'count',
    ),
    'endpoint_databases': (
        'allocated_bytes', 'memory_used', 'user_attachments', 'page_reads_per_second', 'page_writes_per_second', 'oldest_age_seconds',
    ),
    'version_distribution': (
        'count',
    ),
}
# Name: label, scope, whether it is a rate, whether the collector derived it
FIREBIRD_TRENDS = {
    'io.page_reads': ('Page reads / second', 'database', True, False),
    'io.page_writes': ('Page writes / second', 'database', True, False),
    'records.record_inserts': ('Record inserts / second (not commits)', 'database', True, False),
    'records.record_updates': ('Record updates / second (not commits)', 'database', True, False),
    'records.record_deletes': ('Record deletes / second (not commits)', 'database', True, False),
    'attachments.user': ('Visible user attachments', 'database', False, False),
    'transactions.visible_total': ('Visible transactions', 'database', False, False),
    'memory.memory_used': ('Database memory used (bytes)', 'database', False, False),
    'io.page_fetches': ('page fetches / second', 'database', True, False),
    'io.page_marks': ('page marks / second', 'database', True, False),
    'records.record_seq_reads': ('record seq reads / second', 'database', True, False),
    'records.record_idx_reads': ('record idx reads / second', 'database', True, False),
    'records.record_backouts': ('record backouts / second', 'database', True, False),
    'records.record_purges': ('record purges / second', 'database', True, False),
    'records.record_expunges': ('record expunges / second', 'database', True, False),
    'records.record_locks': ('record locks / second', 'database', True, False),
    'records.record_waits': ('record waits / second', 'database', True, False),
    'records.record_conflicts': ('record conflicts / second', 'database', True, False),
    'records.backversion_reads': ('backversion reads / second', 'database', True, False),
    'records.fragment_reads': ('fragment reads / second', 'database', True, False),
    'records.record_rpt_reads': ('record rpt reads / second', 'database', True, False),
    'records.record_imgc': ('record imgc / second', 'database', True, False),
    'memory.memory_allocated': ('memory allocated (bytes)', 'database', False, False),
    'memory.max_memory_used': ('max memory used (bytes)', 'database', False, False),
    'memory.max_memory_allocated': ('max memory allocated (bytes)', 'database', False, False),
    'attachments.active_user': ('Visible active user attachments', 'database', False, False),
    'attachments.idle_user': ('Visible idle user attachments', 'database', False, False),
    'transactions.active': ('Visible transactions: active', 'database', False, False),
    'transactions.read_only': ('Visible transactions: read only', 'database', False, False),
    'transactions.oldest_age_seconds': ('Visible transactions: oldest age seconds', 'database', False, False),
    'derived.allocated_bytes': ('Allocated database space (bytes)', 'database', False, True),
    'derived.configured_cache_bytes': ('Configured page cache (bytes)', 'database', False, True),
    'derived.next_minus_oit': ('Next minus OIT (transaction numbers)', 'database', False, True),
    'derived.next_minus_oat': ('Next minus OAT (transaction numbers)', 'database', False, True),
    'derived.next_minus_ost': ('Next minus OST (transaction numbers)', 'database', False, True),
    'connection_count': ('Service-visible attachments', 'server', False, False),
}
MYSQL_TRENDS = {
    'Threads_connected': ('Server connections (includes collectors)', False),
    'Threads_running': ('Server running threads', False),
    'Questions': ('Questions / second (server-wide)', True),
    'Com_select': ('Com_select / second (server-wide)', True),
    'Com_insert': ('Com_insert / second (server-wide)', True),
    'Com_update': ('Com_update / second (server-wide)', True),
    'Com_delete': ('Com_delete / second (server-wide)', True),
    'Com_commit': ('Com_commit / second (server-wide)', True),
    'Com_rollback': ('Com_rollback / second (server-wide)', True),
    'Bytes_received': ('Bytes_received / second (server-wide)', True),
    'Bytes_sent': ('Bytes_sent / second (server-wide)', True),
    'Slow_queries': ('Slow_queries / second (server-wide)', True),
    'Innodb_row_lock_waits': ('Innodb_row_lock_waits / second (server-wide)', True),
    'Innodb_rows_read': ('Innodb_rows_read / second (server-wide)', True),
    'Innodb_rows_inserted': ('Innodb_rows_inserted / second (server-wide)', True),
    'Innodb_rows_updated': ('Innodb_rows_updated / second (server-wide)', True),
    'Innodb_rows_deleted': ('Innodb_rows_deleted / second (server-wide)', True),
}
POSTGRESQL_TRENDS = {
    'numbackends': ('Connected backends (includes collector)', False),
    'xact_commit': ('Commits / second', True),
    'xact_rollback': ('Rollbacks / second', True),
    'blks_read': ('Blocks read / second', True),
    'blks_hit': ('PostgreSQL buffer hits / second', True),
    'tup_returned': ('Tuples returned / second', True),
    'tup_fetched': ('Tuples fetched / second', True),
    'tup_inserted': ('Tuples inserted / second', True),
    'tup_updated': ('Tuples updated / second', True),
    'tup_deleted': ('Tuples deleted / second', True),
    'temp_files': ('Temporary files / second', True),
    'temp_bytes': ('Temporary bytes / second', True),
    'deadlocks': ('Deadlocks / second', True),
}
SPANS = (30, 120, 720)
SHOWN = 100                                   # rows of a list
RANKED = 20
LARGEST = 2 ** 53 - 1                         # a whole number a chart still places exactly
DECIMAL = re.compile(r'[0-9]+(?:\.[0-9]+)?(?:[eE][+-]?[0-9]+)?')
PLAIN = re.compile(r'[0-9]+(?:\.[0-9]+)?')  # MySQL counters have no exponent


# ---- writing -----------------------------------------------------------------------------------------------------------------------------------------------------------

def _or(value, other):
    return other if value is None else value


def _shown(value):
    """The record as it is displayed: texts on one line, and 2.0 as 2."""
    if isinstance(value, dict):
        return {key: _shown(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_shown(item) for item in value]
    if isinstance(value, float) and value.is_integer() and abs(value) < 1e21:
        return int(value)
    return ddn._display(value)


def _record(name, title, fields):
    return ddn.declaration('element', name, 'record', {
        'title': ddn._label(text(title)), 'metadata': {'x_record': {**_shown(fields), 'native_json': json_text(fields)}}, 'tags': ['observations']})


def _view(name, title, profile, options, records=()):
    long_title = {'description': title} if len(title.encode('utf-16-le', 'surrogatepass')) > 2048 else {}
    return ddn.declaration('view', name, profile, {'title': ddn._label(title), **long_title, 'selection': {'include': []}, 'projection': {
        'options': {**options, **({'records': [ddn.ref(record) for record in records]} if records else {})}}})


def _table(name, title, records, columns):
    return _view(name, title, 'table.records@1', {'columns': [
        {'id': f'c_{index}', 'path': path, 'label': label} for index, (path, label) in enumerate(columns)]}, records)


def _stack(name, title, parts):
    """Views one under the other."""
    return _view(name, title, 'panels.composed@1', {'columns': 1, 'panels': [
        {'target': ddn.ref(view), 'kind': 'view', 'title': label, 'layout': {'row': row, 'column': 0}} for row, (view, label) in enumerate(parts)]})


def _listing(name, title, rows, fields, module, empty='No visible observations'):
    if not rows:
        rows, fields = [{'observation': empty}], ['observation']
    body = ''.join(_record(f'r{index}', _or(row.get(fields[0]), 'NULL'), {key: text(_or(row.get(key), 'NULL')) for key in fields})
                   for index, row in enumerate(rows))
    return ddn.header(module) + body + _table(name, title, [f'r{index}' for index in range(len(rows))],
                                              [(f'metadata.x_record.{key}', key.replace('_', ' ')) for key in fields])


def _rows(group):
    return (at(group, 'values', 'rows') or []) if at(group, 'status') == 'available' else []


# ---- rankings ----------------------------------------------------------------------------------------------------------------------------------------------------------

def _rank_label(row):
    if row.get('table_name') is not None:
        return row['table_name']
    if row.get('kind'):
        return f"{text(row['kind'])} (system flag {text(_or(row.get('system_flag'), 'unknown'))})"
    if row.get('plugin'):
        return f"{text(row['plugin'])}: active={word(row, 'active')}, admin={word(row, 'admin')}"
    return f"{word(row, 'transport')}: encrypted={text(_or(row.get('encrypted'), 'unknown'))}"


def _placed(raw):
    """The number a chart can place, or nothing: too large to be exact, or so small that it would read as zero."""
    number = float(raw)
    return None if not math.isfinite(number) or number > LARGEST or (number == 0 and re.search('[1-9]', re.split('[eE]', raw)[0])) else number


def _ranked(rows, field):
    found = [(Decimal(row[field]), index, row) for index, row in enumerate(rows) if isinstance(row.get(field), str) and DECIMAL.fullmatch(row[field])]
    found.sort(key=lambda item: (-item[0], item[1]))
    rows, seen = [], {}
    for _value, _index, row in found[:RANKED]:
        label = text(_rank_label(row))
        seen[label] = seen.get(label, 0) + 1                            # a chart needs a place of its own for every bar: equal names are numbered
        rows.append((row[field], _placed(row[field]), label if seen[label] == 1 else f'{label} ({seen[label]})'))
    return rows


def _ranking(sample, category, field):
    if field not in RANKING.get(category, ()):
        return None
    group = at(sample, 'groups', category)
    rows = _ranked(_rows(group), field)
    drawn = [f'r{index}' for index, (_raw, number, _label) in enumerate(rows) if number is not None]
    table = rows or [('Unavailable', None, 'No comparable captured observations')]
    source = ddn.header('scratchrobin.firebird.ranking') + ''.join(_record(f'r{index}', label, {
        'exact': raw, 'geometry': 'Outside chart range' if number is None else 'Approximate', 'value': _shown(_or(number, 0)), 'label': label})
        for index, (raw, number, label) in enumerate(table))
    if drawn:
        source += _view('bars', 'Top20 within captured coverage', 'chart.basic@1',
                        {'mark': 'bar', 'x': 'metadata.x_record.label', 'y': 'metadata.x_record.value'}, drawn)
    source += _table('exact', 'Exact ranked observations', [f'r{index}' for index in range(len(table))], [
        ('title', 'Native category'), ('metadata.x_record.exact', 'Exact value'), ('metadata.x_record.geometry', 'Chart representation')])
    title = field.replace('_', ' ') + (' — capture truncated' if at(group, 'values', 'truncated') else ' — captured observations')
    return source + _stack('ranking', title, [*([('bars', 'Approximate bars')] if drawn else []), ('exact', 'Exact values')])


def ranking(data):
    return _ranking(data.get('sample'), data.get('category'), data.get('field'))


def fleet_ranking(data):
    """Databases of all servers, or of one; or how many servers run each version."""
    snapshot, metric = data.get('snapshot'), data.get('metric')
    servers = at(snapshot, 'servers') or []
    if metric == 'version_distribution':
        counts = {}
        for server in servers:
            label = f"{server.get('version') or 'Unknown version'} / {server.get('architecture') or 'Unknown architecture'}"
            counts[label] = counts.get(label, 0) + 1
        rows, category, field = [{'table_name': label, 'count': str(count)} for label, count in counts.items()], 'version_distribution', 'count'
    else:
        if not data.get('engine_mode'):
            servers = [{'server_id': at(snapshot, 'navigation', 'server_id'), 'name': at(snapshot, 'navigation', 'name'), 'aggregate': at(snapshot, 'aggregate')}]
        rows, category, field = [{**(database.get('metrics') or {}), 'table_name': f"{word(server, 'name')} [{word(server, 'server_id')}] / "
                                  f"{word(database, 'name')} [{word(database, 'target_id')}]"}
                                 for server in servers for database in at(server, 'aggregate', 'ranked_databases') or []], 'endpoint_databases', metric
    return _ranking({'groups': {category: {'status': 'available', 'values': {'rows': rows}}}}, category, field)


# ---- lists -------------------------------------------------------------------------------------------------------------------------------------------------------------

def activity(data):
    sample, category, wanted = data.get('sample'), data.get('category'), str(data.get('filter') or '').strip().lower()
    if category not in ACTIVITY:
        raise ValueError('Unsupported activity category.')
    label, fields = ACTIVITY[category]
    group = ({'status': 'available', 'values': {'rows': at(sample, 'findings') or []}}
             if category == 'findings' and at(sample, 'status') in ('available', 'partial') else at(sample, 'groups', category))
    rows = [row for row in _rows(group)[:SHOWN] if not wanted or any(wanted in text(_or(row.get(field), '')).lower() for field in fields)]
    empty = ('No matching captured rows' if wanted else 'No visible rows in this snapshot') if at(group, 'status') == 'available' else 'Source unavailable'
    return _listing('activity', label, rows, list(fields), 'scratchrobin.firebird.activity', empty)


def details(data):
    result = data.get('result') or {}
    fields = {'accounts': ['user_name', 'plugin', 'active', 'admin', 'first_name', 'middle_name', 'last_name'],
              'receipts': ['operation_id', 'operation_kind', 'database', 'stage', 'unknown_outcome', 'post_state_required', 'server_completed',
                           'service_handle_released', 'updated_at']}.get(result.get('operation'), ['name', 'value'])
    return _listing('details', 'Authorized native details', (result.get('rows') or [])[:SHOWN], fields, 'scratchrobin.firebird.monitoring.details')


def _call(row):
    return (f"{word(row, 'call_id')} caller={text(_or(row.get('caller_id'), 'none'))} {text(row['package_name']) + '.' if row.get('package_name') else ''}"
            f"{text(_or(row.get('object_name'), 'dynamic SQL'))} line={text(_or(row.get('source_line'), 'unknown'))} "
            f"column={text(_or(row.get('source_column'), 'unknown'))}")


def statement(data):
    result = data.get('result') or {}
    rows = [{'source': field.replace('_', ' '), 'text': _or(at(result, field, 'value'), 'Unavailable'),
             'truncated': 'Yes' if at(result, field, 'truncated') else 'No'} for field in ('sql_text', 'explained_plan')]
    stack = result.get('call_stack')
    if stack:
        calls = '\n'.join(_call(row) for row in stack.get('rows') or []) or 'No visible calls in this snapshot'
        rows.append({'source': 'Native PSQL call stack', 'text': calls if stack.get('status') == 'available' else 'Unavailable',
                     'truncated': 'Yes' if stack.get('truncated') else 'No'})
    return _listing('statement', 'Native statement inspection', rows, ['source', 'text', 'truncated'], 'scratchrobin.firebird.statement')


def catalogs(data):
    """The databases of a server whose catalogs were captured."""
    entries = data.get('entries') or []
    return ddn.header('scratchrobin.firebird.server') + ''.join(_record(f'db_{index}', entry.get('label'), {
        'target_id': entry.get('target_id'), 'status': entry.get('status'), 'coverage': entry.get('coverage') or 'unavailable',
        'objects': text(_or(entry.get('objects'), 'unknown')), 'uid': f"firebird:{word(data, 'endpoint_id')}:{word(entry, 'target_id')}:database"})
        for index, entry in enumerate(entries)) + _table('server', 'Registered Firebird databases', [f'db_{index}' for index in range(len(entries))], [
            ('title', 'Database'), ('metadata.x_record.status', 'Capture'), ('metadata.x_record.coverage', 'Coverage'), ('metadata.x_record.objects', 'Objects')])


def publications(data):
    """Publications and the tables in them, as the server lists them. Replica nodes and delays are not known and never drawn."""
    groups = [at(data.get('sample'), 'groups', name) for name in ('publication_details', 'publication_table_details')]
    known, parts = {'p': {}, 't': {}}, []

    def node(kind, name, label):
        if name not in known[kind]:
            known[kind][name] = f'{kind}{len(known[kind])}'
            parts.append((known[kind][name], ddn.declaration('element', known[kind][name], 'record', {'title': text(_or(label, 'Unknown'))})))
        return known[kind][name]

    for row in _rows(groups[0])[:SHOWN]:
        node('p', row.get('publication_name'), f"{word(row, 'publication_name')}: active={text(_or(row.get('active_flag'), 'unknown'))}, "
                                               f"auto-enable={text(_or(row.get('auto_enable'), 'unknown'))}")
    links = []
    for index, row in enumerate(_rows(groups[1])[:SHOWN]):
        ends = [node('p', row.get('publication_name'), f"{word(row, 'publication_name')}: attributes not captured"), node('t', row.get('table_name'), row.get('table_name'))]
        links.append((f'm{index}', ddn.declaration('relation', f'm{index}', 'flow', {
            'title': 'publication membership', 'endpoints': [{'definition': ddn.ref(end)} for end in ends]})))
    if not parts:
        seen = all(at(group, 'status') == 'available' for group in groups)
        parts.append(('empty', ddn.declaration('element', 'empty', 'record', {
            'title': 'No visible publications or memberships' if seen else 'Publication sources unavailable'})))
    parts += links
    return (ddn.header('scratchrobin.firebird.publications') + ''.join(source for _name, source in parts) +
            ddn.declaration('view', 'publications', 'sbn@1', {
                'title': 'Observed publication membership — not replication health', 'selection': {'include': [ddn.ref(name) for name, _source in parts]},
                'layout': {'algorithm': 'layered'}}) +
            ''.join(f"    use {ddn.quoted(name)} named {ddn.quoted('appearance:' + name)}\n" for name, _source in parts))


# ---- trends ------------------------------------------------------------------------------------------------------------------------------------------------------------

def _samples(data, known, name):
    if data.get('metric') not in known or data.get('limit', 120) not in SPANS:
        raise ValueError(f'Unsupported {name} trend selection.')
    return (at(data.get('snapshot'), 'samples') or [])[-data.get('limit', 120):]


def _observation(sample, exact, reason, epoch, coverage, form=DECIMAL):
    """One point. The reason a value cannot be drawn is kept in its place; nothing is filled in between."""
    elapsed = sample.get('runtime_elapsed_seconds')
    number = _placed(exact) if isinstance(exact, str) and form.fullmatch(exact) else None
    if not reason:
        timed = isinstance(elapsed, (int, float)) and not isinstance(elapsed, bool) and elapsed >= 0
        reason = ('metric unavailable' if exact is None else 'source epoch unavailable' if not epoch else
                  'monotonic time unavailable' if not timed else 'outside chart numeric range' if number is None else '')
    return {'exact': exact, 'number': None if reason else number, 'elapsed': elapsed, 'epoch': epoch, 'observed': sample.get('ended_at'),
            'coverage': coverage, 'reason': reason or 'observed'}


def _trend(points, title, module):
    source = ddn.header(module) + ''.join(_record(f'r{index}', _or(point.get('observed'), 'Unavailable'), {
        name: text(_or(point.get(key), 'Unavailable')) for name, key in (('value', 'exact'), ('elapsed', 'elapsed'), ('epoch', 'epoch'), ('coverage', 'coverage'), ('reason', 'reason'))})
        for index, point in enumerate(points or [{'reason': 'No retained observations'}]))
    drawn = [(f'p{index}', point) for index, point in enumerate(points) if point['number'] is not None]
    if drawn:
        source += ''.join(_record(name, text(point['observed']), {'elapsed': _shown(point['elapsed']), 'value': _shown(point['number'])}) for name, point in drawn)
        source += _view('chart', 'Retained observations — approximate chart, no interpolation', 'chart.basic@1', {
            'mark': 'point', 'x_type': 'number', 'x': 'metadata.x_record.elapsed', 'y': 'metadata.x_record.value'}, [name for name, _point in drawn])
    source += _table('detail', 'Exact retained values and gaps', [f'r{index}' for index in range(len(points) or 1)], [
        ('title', 'Received (UTC)'), ('metadata.x_record.elapsed', 'Elapsed seconds'), ('metadata.x_record.value', 'Exact value'),
        ('metadata.x_record.reason', 'Observation / gap'), ('metadata.x_record.coverage', 'Coverage'), ('metadata.x_record.epoch', 'Epoch')])
    return source + _stack('trends', title, [*([('chart', 'Retained sample points')] if drawn else []), ('detail', 'Exact observations')])


def _ready(sample):
    return sample.get('status') in ('available', 'partial')


def firebird_trends(data):
    points = []
    for sample in _samples(data, FIREBIRD_TRENDS, 'Firebird'):
        label, scope, rate, derived = FIREBIRD_TRENDS[data['metric']]
        group, _dot, field = data['metric'].partition('.')
        exact, reason, rates = None, '', sample.get('rates')
        if sample.get('scope') != scope:
            reason = 'wrong source scope'
        elif not _ready(sample):
            reason = 'source unavailable'
        elif rate:
            if at(rates, 'status') != 'available':
                reason = at(rates, 'reason') or 'rate unavailable'
            else:
                exact = at(rates, 'per_second', data['metric'])
        elif derived:
            exact = at(sample, 'derived', field)
        elif at(sample, 'groups', group, 'status') == 'available':
            exact = at(sample, 'groups', group, 'values', field) if field else at(sample, 'groups', group, 'values')
        points.append(_observation(sample, exact, reason, at(rates, 'epoch') if rate else sample.get('source_epoch'), sample.get('coverage')))
    return _trend(points, FIREBIRD_TRENDS[data['metric']][0], 'scratchrobin.firebird.trends')


def mysql_trends(data):
    scope, engine, metric, points = data.get('scope'), data.get('engine', 'mysql'), data.get('metric'), []
    if scope not in ('server', 'database') or engine not in ('mysql', 'mariadb'):
        raise ValueError('Unsupported MySQL trend selection.')
    for sample in _samples(data, MYSQL_TRENDS, 'MySQL'):
        rate, rates, status = MYSQL_TRENDS[metric][1], sample.get('rates'), at(sample, 'groups', 'status')
        exact, reason = None, ''
        if sample.get('scope') != scope:
            reason = 'wrong source scope'
        elif not sample.get('transaction_completed') or not _ready(sample):
            reason = 'source unavailable or transaction incomplete'
        elif at(status, 'status') != 'available':
            reason = 'global status unavailable'
        elif rate and at(rates, 'status') != 'available':
            reason = at(rates, 'reason') or 'rate baseline unavailable'
        else:
            exact = at(rates, 'per_second', metric) if rate else next(
                (row.get('variable_value') for row in at(status, 'rows') or [] if row.get('variable_name') == metric), None)
            if exact is None:
                reason = at(rates, 'gaps', metric) or ''
        identity = at(sample, 'identity', 'server_uid' if engine == 'mariadb' else 'server_uuid')
        epoch = json_text([sample['source_epoch'], identity]) if sample.get('source_epoch') and identity else None
        points.append(_observation(sample, exact, reason, epoch, 'Server-wide; permission-filtered', PLAIN))
    return _trend(points, f"{'MariaDB' if engine == 'mariadb' else 'MySQL'} {scope} collector — {MYSQL_TRENDS[metric][0]}", f'scratchrobin.{engine}.trends')


def postgresql_trends(data):
    scope, chosen, metric, points = data.get('scope'), text(_or(data.get('database'), '')), data.get('metric'), []
    if scope not in ('server', 'database'):
        raise ValueError('Unsupported PostgreSQL trend selection.')
    for sample in _samples(data, POSTGRESQL_TRENDS, 'PostgreSQL'):
        rate, group = POSTGRESQL_TRENDS[metric][1], at(sample, 'groups', 'database')
        row = next((item for item in at(group, 'rows') or [] if word(item, 'datid') == chosen), None)
        exact, reason = None, ''
        if sample.get('scope') != scope:
            reason = 'wrong source scope'
        elif not sample.get('transaction_completed') or not _ready(sample):
            reason = 'source unavailable or transaction incomplete'
        elif at(group, 'status') != 'available':
            reason = 'database statistics unavailable'
        elif row is None:
            reason = 'selected database not observed'
        elif rate and row.get('rate_state') != 'available':
            reason = row.get('rate_state') or 'rate baseline unavailable'
        else:
            exact = at(row, 'rates_per_second', metric) if rate else row.get(metric)
        started = at(sample, 'identity', 'postmaster_started_at')
        epoch = json_text([sample['source_epoch'], started, chosen, at(row, 'stats_reset')]) if sample.get('source_epoch') and started else None
        points.append(_observation(sample, exact, reason, epoch, 'limited inventory' if at(group, 'truncated') else at(group, 'visibility') or 'unavailable'))
    return _trend(points, f"PostgreSQL database OID {chosen or 'unselected'} — {POSTGRESQL_TRENDS[metric][0]}", 'scratchrobin.postgresql.trends')


# ---- workload and maps -------------------------------------------------------------------------------------------------------------------------------------------------

def _cell(value):
    return 'Unavailable' if value is None else json_text(value) if isinstance(value, (dict, list)) else text(value)


def workload(data):
    snapshot = data.get('snapshot')
    groups = at(snapshot, 'groups') or {}

    def rows(name):
        return (at(groups, name, 'rows') or []) if at(groups, name, 'status') == 'available' else []

    return panel_files([
        panel('coverage', 'MySQL workload coverage', [
            ('Scope', _or(at(snapshot, 'schema_name'), 'Server')), ('Native identity', at(snapshot, 'identity', 'server_uuid')),
            ('Basis', 'Cumulative native summaries; timers in picoseconds; no inferred rates'),
            ('Reset observation', 'FIRST_SEEN / observed decreases; undetected resets remain possible'),
            *((name, at(group, 'status'), at(group, 'scope'), 'Top 100; truncated' if at(group, 'truncated') else '') for name, group in groups.items()),
            *((key, _cell(value)) for row in rows('workload_settings') for key, value in row.items()),
            *((row.get('variable_name'), row.get('variable_value')) for row in rows('workload_epoch')),
            *((row.get('name'), row.get('enabled')) for row in rows('workload_consumers')),
            *((row.get('family'), f"Enabled {word(row, 'enabled_count')}/{word(row, 'instrument_count')}; timed {word(row, 'timed_count')}")
              for row in rows('workload_instruments'))]),
        panel('waits', 'Server waits — not attributed to selected digest', [
            (row.get('event_name'), row.get('sum_timer_wait'), f"picoseconds; count {word(row, 'count_star')}") for row in rows('workload_waits')[:10]]),
        panel('indexes', 'Native index activity — not attributed to selected digest', [
            (f"{word(row, 'object_schema')}.{word(row, 'object_name')} / {text(_or(row.get('index_name'), 'no index'))}", row.get('sum_timer_wait'),
             f"picoseconds; reads {word(row, 'count_read')}; writes {word(row, 'count_write')}") for row in rows('workload_indexes')[:10]]),
    ], 'MySQL workload observations', 'scratchrobin.mysql.workload')['dashboard.sbnd']


def outlines(data):
    """Shapes from a query result or a cell, as outlines."""
    rows = [row for row in data.get('rows') or [] if row.get('map_geometry')]
    return _map(rows, data.get('map_mode')) if rows else None


# Name: the writer, and the view to show
FIGURES = {
    'firebird.ranking': (ranking, 'ranking'), 'firebird.fleet_ranking': (fleet_ranking, 'ranking'), 'firebird.activity': (activity, 'activity'),
    'firebird.details': (details, 'details'), 'firebird.statement': (statement, 'statement'), 'firebird.catalogs': (catalogs, 'server'),
    'firebird.publications': (publications, 'publications'), 'firebird.trends': (firebird_trends, 'trends'), 'mysql.trends': (mysql_trends, 'trends'),
    'postgresql.trends': (postgresql_trends, 'trends'), 'mysql.workload': (workload, 'dashboard'), 'map': (outlines, 'spatial')}


def write(name, data):
    """The workspace of a figure, or nothing when there is nothing to draw."""
    if name not in FIGURES or not isinstance(data, dict):
        raise ValueError('There is no figure of this name.')
    writer, view = FIGURES[name]
    try:
        source = writer(data)
    except (AttributeError, KeyError, TypeError, IndexError):
        raise ValueError('The data of this figure is not in the expected form.') from None
    return None if source is None else ddn.workspace({f'{view}.sbnd': source}, f'{view}.sbnd', view)
