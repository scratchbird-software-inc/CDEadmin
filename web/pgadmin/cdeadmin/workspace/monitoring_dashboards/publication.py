##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""A dashboard whose layout a person made: what it may hold, and the live values put into it.

It may hold one table, fed by the collector of its own engine and scope, and views of that table. It cannot bring a source, a query, another record or a
file of its own. What is stored holds no measured value; :func:`bind` writes the current values into a copy."""

from functools import lru_cache
import re

from ...ddn_render import graph_view, grid, parse, short_form
from ...ddn_render.scene import build_scene
from ..assets import ProjectAssetError
from ..diagram_edit import Source
from ..sbn_format import upgrade_workspace
from .. import ddn_source as ddn
from . import ENGINES, measured, standard
from .panels import COLUMNS, FILE, MAX_BYTES, UNAVAILABLE

EMPTY = [UNAVAILABLE, '', '']
VIEW = {'id', 'title', 'name', 'description', 'kind', 'profile', 'selection', 'projection', 'layout', 'legend', 'style', 'background', 'border', 'shadow',
        'opacity', 'padding', 'text', 'table', 'tags', 'grid', 'guides', 'rulers', 'snap', 'decorations', 'chrome', 'display', 'design', 'notes', 'surface',
        'region', 'regions', 'layers', 'navigation', 'role_defaults', 'defaults', 'subtype', 'animation', 'model'}
STYLE = {'classes', 'font', 'font_size', 'hachure', 'look', 'paper', 'roughness', 'seed', 'sheets', 'theme'}
GRID = {'width', 'max_width', 'column_width', 'row_height', 'wrap', 'overflow', 'max_lines', 'line_height', 'padding', 'gap', 'font', 'align', 'valign',
        'borders', 'stripes', 'header', 'row_header', 'columns', 'rows', 'cells', 'hierarchy'}
OPTIONS = {'table.records@1': {'columns', 'filter', 'records', 'order', 'missing', 'width', 'grid'},
           'panels.composed@1': {'columns', 'panels', 'grid', 'records'}}

NAME, FIELD = '[a-f0-9]{2,1024}', '[a-f0-9]{2,128}'


def _one(*words):
    """One of these words, as a row name holds them."""
    return '(?:%s)' % '|'.join(word.encode().hex() for word in words)


def _fleet(engine, identity):
    return [f"{engine}_fleet_[1-9][0-9]*_{NAME}_{_one('name', 'collector', 'freshness', 'heartbeat', identity, 'observed_at')}"]


STATUS = (
    'Uptime', 'Uptime_since_flush_status', 'Threads_connected', 'Threads_running', 'Connections', 'Aborted_connects', 'Aborted_clients', 'Questions',
    'Com_select', 'Com_insert', 'Com_update', 'Com_delete', 'Com_commit', 'Com_rollback', 'Bytes_received', 'Bytes_sent', 'Slow_queries',
    'Created_tmp_tables', 'Created_tmp_disk_tables', 'Innodb_buffer_pool_read_requests', 'Innodb_buffer_pool_reads', 'Innodb_buffer_pool_pages_data',
    'Innodb_buffer_pool_pages_dirty', 'Innodb_data_reads', 'Innodb_data_writes', 'Innodb_row_lock_waits', 'Innodb_row_lock_time', 'Innodb_rows_read',
    'Innodb_rows_inserted', 'Innodb_rows_updated', 'Innodb_rows_deleted')
ARIA = (
    'Aria_pagecache_blocks_not_flushed', 'Aria_pagecache_blocks_unused', 'Aria_pagecache_blocks_used', 'Aria_pagecache_read_requests',
    'Aria_pagecache_reads', 'Aria_pagecache_write_requests', 'Aria_pagecache_writes', 'Aria_transaction_log_syncs', 'Key_blocks_not_flushed',
    'Key_blocks_unused', 'Key_blocks_used', 'Key_read_requests', 'Key_reads', 'Key_write_requests', 'Key_writes')
SETTINGS = ('max_connections', 'innodb_page_size', 'innodb_buffer_pool_size', 'read_only', 'event_scheduler')
_COMMON = [
    f"{{0}}_storage_{NAME}_{_one('engine', 'tables_count', 'estimated_rows', 'data_bytes', 'index_bytes')}",
    f"{{0}}_activity_{NAME}_" + _one('processlist_id', 'processlist_user', 'processlist_db', 'processlist_command', 'processlist_time', 'processlist_state')]
APPLIER = (
    'channel_name', 'total_active_time_duration', 'last_applier_start', 'transactions_committed_count', 'transactions_ongoing_count',
    'transactions_pending_count', 'transactions_committed_size_bytes_sum', 'transactions_ongoing_full_size_bytes_sum',
    'transactions_ongoing_progress_size_bytes_sum', 'transactions_pending_size_bytes_sum', 'events_committed_count', 'waits_for_work_from_source_count',
    'waits_for_work_from_source_sum_time', 'waits_for_available_worker_count', 'waits_for_available_worker_sum_time',
    'waits_commit_schedule_dependency_count', 'waits_commit_schedule_dependency_sum_time', 'waits_for_worker_queue_memory_count',
    'waits_for_worker_queue_memory_sum_time', 'waits_worker_queues_full_count', 'waits_worker_queues_full_sum_time', 'waits_due_to_commit_order_count',
    'waits_due_to_commit_order_sum_time', 'time_to_read_from_relay_log_sum_time')
MYSQL = [
    *(item.replace('{0}', 'mysql') for item in _COMMON),
    f"mysql_status_{_one(*STATUS)}_{_one('variable_name', 'variable_value')}", f"mysql_settings_{_one('settings')}_{_one(*SETTINGS, 'super_read_only')}",
    f"mysql_replication_{NAME}_{_one('channel_name', 'service_state', 'last_error_number')}",
    'mysql_alert_summary_[01]', f'mysql_alert_{FIELD}_(?:state|condition|value|source|observed_at|action|delivery)',
    'mysql_workload_summary_(?:[0-9]|1[01])', f"mysql_workload_settings_{_one('settings')}_" + _one(
        'performance_schema', 'digests_size', 'max_digest_length', 'stored_digest_length', 'slow_query_log', 'log_output', 'long_query_time'),
    f"mysql_workload_consumers_{NAME}_{_one('name', 'enabled')}",
    f"mysql_workload_instruments_{NAME}_{_one('family', 'instrument_count', 'enabled_count', 'timed_count')}",
    f"mysql_workload_epoch_{NAME}_{_one('variable_name', 'variable_value')}",
    f"mysql_workload_digests_{NAME}_{_one('sum_timer_wait', 'count_star', 'sum_rows_examined')}",
    'mysql_component_summary_[0-2]', f'mysql_applier_metrics_{NAME}_{_one(*APPLIER)}',
    f'mysql_applier_worker_{NAME}_' + _one('channel_name', 'worker_id', 'thread_id', 'ongoing_transaction_type', 'ongoing_transaction_full_size_bytes',
                                           'ongoing_transaction_applied_size_bytes'),
    'mysql_gr_flow_control_' + _one('Gr_flow_control_throttle_count', 'Gr_flow_control_throttle_time_sum', 'Gr_flow_control_throttle_active_count',
                                    'Gr_flow_control_throttle_last_throttle_timestamp') + '_' + _one('variable_name', 'variable_value')]
MARIADB = [
    *(item.replace('{0}', 'mariadb') for item in _COMMON),
    f'mariadb_status_{_one(*STATUS, *ARIA)}_' + _one('variable_name', 'variable_value', 'native_variable_name', 'unit', 'metric_kind'),
    f"mariadb_settings_{_one('settings')}_{_one(*SETTINGS, 'aria_pagecache_buffer_size', 'key_buffer_size', 'wsrep_on')}",
    f'mariadb_replication_{NAME}_' + _one('channel_name', 'slave_io_running', 'slave_sql_running', 'last_io_errno', 'last_sql_errno',
                                          'seconds_behind_master', 'gtid_io_pos'),
    'mariadb_wsrep_summary_[0-5]', 'mariadb_engines_summary_[0-4]',
    'mariadb_wsrep_' + _one('wsrep_ready', 'wsrep_connected', 'wsrep_cluster_size', 'wsrep_cluster_status', 'wsrep_local_state_comment',
                            'wsrep_local_recv_queue_avg', 'wsrep_flow_control_paused') + '_' + _one('variable_name', 'native_variable_name', 'variable_value'),
    f'mariadb_engines_{NAME}_' + _one('engine', 'support', 'transactions', 'xa', 'savepoints', 'tables_count', 'data_bytes', 'index_bytes')]
POSTGRESQL = [
    f'database_[0-9]+_{NAME}_(?:[0-9]|1[0-5])', f'replica_[0-9]+_{NAME}_[0-9]', f'io_{NAME}_[0-7]', f'(?:lock|setting)_{NAME}_0']
# The rows named after something on the server; the fixed rows come from the standard dashboard itself.
NAMED = {
    'firebird': {'engine': ['server_[0-9]+_[0-8]', 'aggregate_[0-9]+_1?[0-9]', f'fleetdb_[0-9]+_{NAME}_(?:[0-9]|1[0-2]|finding_{NAME})'],
                 'server': [f'database_{NAME}_(?:[0-9]|1[0-3]|finding_{NAME})'], 'database': []},
    'postgresql': {'engine': [f'server_[0-9]+_{NAME}_[0-8]', f'fleetdb_[0-9]+_{NAME}_{NAME}_[0-8]'], 'server': POSTGRESQL,
                   'database': [*POSTGRESQL, f'table_[0-9]+_{NAME}_(?:[0-9]|1[01])']},
    'mysql': {'engine': _fleet('mysql', 'server_uuid'), 'server': MYSQL, 'database': MYSQL},
    'mariadb': {'engine': _fleet('mariadb', 'server_uid'), 'server': MARIADB, 'database': MARIADB},
    'duckdb': {'engine': _fleet('duckdb', 'target_id'), 'server': [], 'database': []},
    'sqlite': {'engine': _fleet('sqlite', 'target_id'), 'server': [], 'database': []}}


@lru_cache(maxsize=None)
def _allowed(engine, scope):
    fixed = frozenset(measured(engine, scope, None))
    return fixed, re.compile('|'.join(NAMED[engine][scope]) or r'(?!)')


def _check(held, message):
    if not held:
        raise ProjectAssetError(message)


def _notation(held, at):
    _check(held, f'Invalid dashboard notation, line {at.line}.')


def _value(node):
    """A property exactly as written. Anything that could be read in two ways is refused."""
    words, quoted = node.tokens[1:], node.quoted[1:]
    _notation(not any('"' in word for word, held in zip(words, quoted) if not held), node)         # a quotation mark that is not closed
    if node.head in ('title', 'description') and node.children:             # a text of several lines
        return ''
    if not node.children:
        if words in (['empty', 'list'], ['empty', 'record']) and not any(quoted):
            return [] if words[1] == 'list' else {}
        _notation(len(words) == 1, node)
        return parse._scalar(words[0], quoted[0])
    _notation(not words, node)
    if all(child.head == 'item' and not child.quoted[0] for child in node.children):
        return [_value(child) for child in node.children]
    return _record(node.children)


def _record(nodes):
    found = {}
    for node in nodes:
        _notation(node.head not in found and (node.head != 'item' or node.quoted[0]), node)
        found[node.head] = _value(node)
    return found


def _without_source(text):
    """The text with its source statements blanked, and those statements. The reader of the short form does not know a source."""
    file, taken = Source(text), []
    for start in reversed([at for at in file.top() if file.tokens(at)[0] == 'source']):
        stop = file.end(start)
        taken[:0] = file.lines[start:stop]
        file.replace(start, stop, [''] * (stop - start))
    return file.text(), '\n'.join(taken)


def _declared(text):
    """The statements of the file as ``(kind, name, role, properties, targets of use)``. Every line has to be understood."""
    for node in parse.parse_tree(text):
        _check(node.head in ('version', 'source', 'data', 'view') or node.head == 'style' and len(node.tokens) == 2,
               f'A dashboard holds only its data and views, not “{node.head}” (line {node.line}).')
    rest, source = _without_source(text)
    try:
        nodes = [*parse.parse_tree(source), *parse.parse_tree(short_form.expanded(rest))]
    except parse.DDNParseError as error:
        raise ProjectAssetError(f'Invalid dashboard notation: {error}') from error
    found, names, versions = [], set(), 0
    for node in nodes:
        kind, words = node.head, node.tokens
        if kind == 'version':
            versions += 1
            _notation(words[1:] == [ddn.CONTRACT] and versions == 1 and not node.children, node)
            continue
        if kind == 'style':
            _notation(not node.children, node)
            continue
        _check(kind in ('source', 'data', 'view'), f'A dashboard holds only its data and views, not “{kind}” (line {node.line}).')
        _notation(len(words) == (2 if kind == 'data' else 4) and (kind == 'data' or words[2] == 'as' and not node.quoted[2]) and words[1] not in names, node)
        names.add(words[1])
        blocks = [child for child in node.children if child.head == 'with']
        uses = [child for child in node.children if child.head == 'use']
        _notation(len(blocks) + len(uses) == len(node.children) and len(blocks) < 2 and (kind == 'view' or not uses), node)
        props = _record(blocks[0].children) if blocks and len(blocks[0].tokens) == 1 else {}
        _notation(props.get('id', words[1]) == words[1], node)
        found.append((kind, words[1], words[3] if len(words) == 4 else '', props, [use.tokens[1] for use in uses if len(use.tokens) > 1]))
    return found


def _names(value):
    """The names a list of references points to, in this file."""
    items = value if isinstance(value, list) else [value]
    _check(all(isinstance(item, (str, dict)) for item in items), 'Invalid dashboard reference.')
    _check(all(item.get('file', FILE) == FILE and isinstance(item.get('id'), str) for item in items if isinstance(item, dict)), 'Invalid dashboard reference.')
    return [item if isinstance(item, str) else item['id'] for item in items]


def _whole(value, low, high):
    return type(value) is int and low <= value <= high


def _list_of(value, required, optional=()):
    """Whether this is a list of records with these properties and no others."""
    return isinstance(value, list) and all(isinstance(item, dict) and set(required) <= set(item) <= {*required, *optional} for item in value)


def _table_options(options):
    """The choices of a table: which columns and rows it shows, in what order."""
    columns, filters, order = (options.get(key, []) for key in ('columns', 'filter', 'order'))
    return (isinstance(columns, list) and all(isinstance(item, dict) and item.get('path', item.get('id')) in COLUMNS for item in columns) and
            _list_of(filters, ('key', 'op', 'value')) and all(item['op'] in ('eq', 'in') for item in filters) and
            _list_of(order, ('key', 'direction')) and all(item['direction'] in ('asc', 'desc') for item in order) and
            options.get('missing', 'error') in ('error', 'skip', 'gap'))


def _panel_places(options, views):
    """Panels name views of this file that are not panel pages themselves, each in a place of its own."""
    wide, taken = options.get('columns', 1), set()
    _check(_whole(wide, 1, 12), 'Dashboard panels need 1 to 12 columns.')
    panels = options.get('panels', [])
    _check(_list_of(panels, ('target', 'kind'), ('title', 'layout')) and len(panels) <= 80 and all(item['kind'] == 'view' for item in panels),
           'Invalid dashboard panels.')
    for index, item in enumerate(panels):
        target = next(iter(_names(item['target'])), None)
        _check(target in views, 'A dashboard panel shows a view that is not in the file.')
        _check(views[target] != 'panels.composed@1', 'A dashboard page cannot hold another page.')
        layout = item.get('layout', {})
        _check(isinstance(layout, dict) and set(layout) <= {'row', 'column', 'rowspan', 'colspan'}, 'Invalid dashboard panels.')
        row, column = layout.get('row', index // wide), layout.get('column', index % wide)
        rows, columns = layout.get('rowspan', 1), layout.get('colspan', 1)
        _check(_whole(row, 0, 100) and _whole(rows, 1, 101 - row) and _whole(column, 0, wide - 1) and _whole(columns, 1, wide - column),
               'A dashboard panel is outside its grid.')
        cells = {(y, x) for y in range(row, row + rows) for x in range(column, column + columns)}
        _check(not cells & taken, 'Dashboard panels overlap.')
        taken |= cells


def _view(text, name, profile, props, uses, known, views):
    _check(set(props) <= VIEW and props.get('profile', profile) == profile, f'The view {name} has a property that is not admitted.')
    style, projection = props.get('style', {}), props.get('projection', {})
    selection = props.get('selection', {})
    _check(all(isinstance(value, dict) for value in (style, projection, selection)) and set(style) <= STYLE,
           f'The view {name} has a property that is not admitted.')
    _check(projection.get('profile', profile) == profile and profile in graph_view.types(), f'The view {name} has an unknown type.')
    options = projection.get('options', {})
    _check(isinstance(options, dict) and set(options) <= OPTIONS.get(profile, set(options)), f'The view {name} has an option that is not admitted.')
    shown = [*uses, *_names(selection.get('include', [])), *_names(options.get('records', []))]
    _check(set(shown) <= known, f'The view {name} shows something that is not in the file.')
    if profile in OPTIONS:
        cells = options.get('grid', {})
        _check(isinstance(cells, dict) and set(cells) <= GRID and not isinstance(grid.read_grid(cells, 1, grid.GridDefaults()), str),
               f'The view {name} has an invalid grid.')
    if profile == 'table.records@1':
        _check(_table_options(options), f'The view {name} has a column the data does not have, or a choice a table does not offer.')
    elif profile == 'panels.composed@1':
        _panel_places(options, views)
    else:
        try:
            drawn = build_scene(text, name)
        except (ValueError, parse.DDNParseError) as error:
            raise ProjectAssetError(f'The view {name} cannot be drawn.') from error
        # A note without a severity is an option the type does not have, or data it lacks; the frame the host chose itself is none.
        _check(not any(item.get('severity', 'error' if item.get('message') else '') == 'error' for item in drawn.get('diagnostics') or []),
               f'The view {name} cannot be drawn.')


def _admit(text, view, scope, engine):
    """The rows of a dashboard that may be published for this engine and scope."""
    declared = _declared(text)
    kinds = {kind: [item for item in declared if item[0] == kind] for kind in ('source', 'data', 'view')}
    source = kinds['source'][0] if len(kinds['source']) == 1 else None
    _check(source and source[1:3] == ('metric_feed', 'host') and source[3].get('update') == 'keyed' and source[3].get('mode', 'host') == 'host',
           'Only the collector host source is admitted.')
    _check(len(kinds['data']) == 1 and kinds['data'][0][1] == 'observations', 'Only observations data is admitted.')
    data = kinds['data'][0][3]
    _check('source' in data and _names(data['source']) == ['metric_feed'] and data.get('key') in ('id', ['id']), 'Invalid metric source binding.')
    _check(data.get('columns') == [{'id': name, 'type': 'text'} for name in COLUMNS] and set(data) <= {'id', 'name', 'columns', 'rows', 'source', 'key'},
           'Invalid metric schema.')
    rows = data.get('rows')
    _check(isinstance(rows, list) and 0 < len(rows) <= 4096 and all(
        isinstance(row, list) and len(row) == len(COLUMNS) and all(isinstance(cell, str) for cell in row) for row in rows),
        'Metric records require string value, unit and rate fields.')
    _check(source[3].get('channel') == f'scratchrobin.{engine}.monitoring.observations' and set(source[3]) <= {'id', 'name', 'mode', 'channel', 'update'},
           'Wrong dashboard engine source.')
    fixed, named = _allowed(engine, scope)
    names = [row[0] for row in rows]
    _check(len(set(names)) == len(names) and all(name in fixed or named.fullmatch(name) for name in names),
           'Unknown, duplicate or wrong-scope metric binding.')
    views = {item[1]: item[2] for item in kinds['view']}
    _check(view in views, 'Selected dashboard view does not exist.')
    known = {item[1] for item in declared}
    for _, name, profile, props, uses in kinds['view']:
        _view(text, name, profile, props, uses, known, views)
    return rows


def _with_values(text, rows, values):
    """The text with other values, units and rates in its rows; every other line stays as it is."""
    written = [[*row[:3], *values.get(row[0], EMPTY)] for row in rows]
    rest, feed = _without_source(text)
    for form in (text, short_form.expanded(rest) + '\n' + feed + '\n'):
        source = Source(form)
        source.set(source.declaration('data', 'observations'), ['rows'], written)
        made = source.text()
        if next((item[3].get('rows') for item in _declared(made) if item[0] == 'data'), None) == written:
            return made
    raise ProjectAssetError('The dashboard values cannot be separated from its layout.')


@lru_cache(maxsize=64)
def _clean(text, view, scope, engine):
    """The admitted text without values, its rows, and its pages."""
    rows = _admit(text, view, scope, engine)
    pages = [item[1] for item in _declared(text) if item[0] == 'view' and item[2] == 'panels.composed@1']
    return _with_values(text, rows, {}), rows, pages


def _workspace(snapshot, text):
    return {'format': ddn.FORMAT, 'entry': FILE, 'view': snapshot['view'], 'files': {FILE: text}}


def _checked(snapshot, scope, engine):
    _check(engine in ENGINES and scope in ('engine', 'server', 'database'), 'Unknown dashboard engine or scope.')
    snapshot = upgrade_workspace(snapshot)
    _check(isinstance(snapshot, dict) and set(snapshot) == {'format', 'entry', 'view', 'files'} and snapshot['format'] == ddn.FORMAT,
           'Expected a dashboard workspace.')
    files = snapshot['files']
    _check(isinstance(files, dict) and list(files) == [FILE] and snapshot['entry'] == FILE and isinstance(snapshot['view'], str),
           f'A dashboard is one file, {FILE}.')
    _check(isinstance(files[FILE], str) and len(files[FILE].encode('utf-8', 'surrogatepass')) <= MAX_BYTES, 'Dashboard source exceeds its admitted limits')
    return snapshot, _clean(files[FILE], snapshot['view'], scope, engine)


def validate_dashboard(snapshot, scope, engine='firebird'):
    """The dashboard without any measured value, or a :class:`ProjectAssetError` that says what is wrong."""
    snapshot, (text, _, _) = _checked(snapshot, scope, engine)
    return _workspace(snapshot, text)


def draft(engine, scope, data, title=None):
    """What a person starts from: the standard dashboard with its row names and without its values."""
    made = standard(engine, scope, data, title)
    return validate_dashboard({key: made[key] for key in ('format', 'entry', 'view', 'files')}, scope, engine)


def bind(snapshot, scope, engine, data):
    """A published dashboard with the current values. A row the collector does not report now reads Unavailable."""
    snapshot, (text, rows, pages) = _checked(snapshot, scope, engine)
    return {**_workspace(snapshot, _with_values(text, rows, measured(engine, scope, data))), 'pages': pages}
