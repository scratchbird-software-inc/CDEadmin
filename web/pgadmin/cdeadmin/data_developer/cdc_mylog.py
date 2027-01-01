##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Following the binary log of a MySQL or MariaDB server for a capture flow (docs/DATA_DEVELOPER.md DD-CDC). The row decoding is ``cdc_binlog``; this opens the replication connection and keeps the position.

Nothing is created on the server: the position (a file and an offset after the last whole transaction) is the flow's own record. Reading is the replication protocol's dump, made by the
application and not by a vendor tool, on a connection of its own with a replica id nobody else uses. The account needs REPLICATION SLAVE; the server must log rows, whole (``binlog_format``
ROW, ``binlog_row_image`` FULL), and must still hold the file the flow stopped at.
"""

from __future__ import annotations

from contextlib import contextmanager
from typing import Any

from . import cdc_binlog as bl, cdc_capture as cap
from .cdc_pglog import LogStop

MAX_EVENTS_PER_PASS = cap.MAX_EVENTS_PER_PASS
ENGINES = ('mysql', 'mariadb')


def _marker(endpoint) -> str:
    return '%s' if endpoint.paramstyle == 'format' else '?'


def _all(endpoint, sql: str, params=()):
    cursor = endpoint.cursor()
    try:
        cursor.execute(sql, params)
        return cursor.fetchall()
    finally:
        endpoint.release(cursor)


def _one(endpoint, sql: str):
    rows = _all(endpoint, sql)
    return rows[0] if rows else ()


def _text(value: Any) -> str:
    return value.decode('utf-8', 'replace') if isinstance(value, (bytes, bytearray)) else str(value)


def _status(endpoint) -> tuple[str, int]:
    """The file and offset the server is writing now."""
    last = None
    for sql in ('SHOW BINARY LOG STATUS', 'SHOW MASTER STATUS'):
        try:
            rows = _all(endpoint, sql)
        except Exception as error:  # noqa: BLE001 - an older server does not know the first form
            last = error
            continue
        if rows:
            return _text(rows[0][0]), int(rows[0][1])
        raise cap.CaptureRefused('The server is not writing a binary log. Turn on log_bin and set the log up again.')
    raise cap.CaptureRefused('The account may not read the server\'s binary-log position (it needs REPLICATION CLIENT or REPLICATION SLAVE).') from last


def look(endpoint, engine: str, table: str, key: Any) -> dict[str, Any]:
    """What this server and table offer a log flow, as refusals that say what to do: ``{database, info, identity, server_id, file, position}``."""
    marker = _marker(endpoint)
    database = _text(_one(endpoint, 'SELECT DATABASE()')[0] or '')
    if not database:
        raise cap.CaptureRefused('Choose the database of the source table.')
    settings = _one(endpoint, 'SELECT @@log_bin, @@binlog_format, @@binlog_row_image, @@server_id')
    if not int(settings[0]):
        raise cap.CaptureRefused('The server does not keep a binary log (log_bin is off). A server administrator turns it on and restarts the server; Studio does not change server settings.')
    if _text(settings[1]).upper() != 'ROW':
        raise cap.CaptureRefused('The server logs statements, not rows (binlog_format is %s). Set it to ROW, which a server administrator does; Studio does not change server settings.' % _text(settings[1]))
    if _text(settings[2]).upper() != 'FULL':
        raise cap.CaptureRefused('The server does not log whole rows (binlog_row_image is %s). Set it to FULL, which a server administrator does; Studio does not change server settings.' % _text(settings[2]))
    identity = str(settings[3])
    if engine == 'mysql':
        uuid = _one(endpoint, 'SELECT @@server_uuid')
        identity = '%s/%s' % (_text(uuid[0]), identity)
        try:
            if int(_one(endpoint, 'SELECT @@binlog_transaction_compression')[0] or 0):
                raise cap.CaptureRefused('The server compresses its transactions (binlog_transaction_compression), which a log flow cannot read. A server administrator turns that off.')
        except cap.CaptureRefused:
            raise
        except Exception:  # noqa: BLE001 - an older server has no such setting
            pass
    rows = _all(endpoint, 'SELECT column_name, data_type, column_type, character_set_name, is_nullable FROM information_schema.columns WHERE table_schema = DATABASE() AND table_name = %s '
                'ORDER BY ordinal_position' % marker, (table,))
    if not rows:
        raise cap.CaptureRefused('The source database has no table %s.' % table)
    info = bl.column_info(rows)
    unknown = bl.unknown_type(info)
    if unknown:
        raise cap.CaptureRefused(unknown)
    for item, row in zip(info, rows):
        item['nullable'] = _text(row[4]).upper() == 'YES'
    indexes: dict[str, list[tuple[int, str]]] = {}
    for name, column, non_unique, sequence in _all(endpoint, 'SELECT index_name, column_name, non_unique, seq_in_index FROM information_schema.statistics WHERE table_schema = DATABASE() '
                                                              'AND table_name = %s' % marker, (table,)):
        if not int(non_unique):
            indexes.setdefault(_text(name), []).append((int(sequence), _text(column)))
    nullable = {c['name'] for c in info if c['nullable']}
    wanted = set(key)
    if not any(wanted >= {c for _s, c in columns} and not ({c for _s, c in columns} & nullable) for columns in indexes.values()):
        raise cap.CaptureRefused('The flow\'s key is not a primary key or a unique index of not-null columns, so a key does not name one row. Choose the table\'s key, or compare the table instead.')
    file_name, position = _status(endpoint)
    return {'database': database, 'info': info, 'identity': identity, 'server_id': int(settings[3]), 'file': file_name, 'position': position}


def _compact(info) -> list[dict[str, Any]]:
    return [{'name': c['name'], 'data_type': c['data_type'], 'type': c['type']} for c in info]


@contextmanager
def dump(provider, route, engine: str, file_name: str, position: int, avoid: int):
    """A replication stream of the server from ``file_name`` at ``position``, on a connection made for it and closed after."""
    from ..providers.mysql_family import binlog_native as native, binlog_stream as stream
    options = {k: v for k, v in dict(route).items()}

    def make(password: str):
        connection = stream.connect(**native.connect_options(options, engine, password))
        try:
            stream.prepare_session(connection, engine)
            return stream.BinlogStream(connection, engine, file_name, position, server_id=native.replica_server_id(avoid), non_block=True)
        except BaseException:
            connection.close()
            raise
    client = provider.client
    if engine == 'mysql':
        def with_values(values):
            if len(values) > 1:
                raise cap.CaptureRefused('This account needs more than one password factor, which a log flow cannot supply.')
            return make(values[0] if values else '')
        opened = client._tool_secrets(options, with_values)
    else:
        opened = client._tool_secret(options, make)
    try:
        yield opened
    finally:
        opened.abort()


def _refused(error: Exception) -> cap.CaptureRefused:
    from ..providers.mysql_family.binlog_stream import BinlogStreamError
    if isinstance(error, BinlogStreamError):
        if error.code in (1227, 1045, 1044, 1142):
            return cap.CaptureRefused('The account may not read the binary log. It needs the REPLICATION SLAVE privilege.')
        if error.code in (1236, 1373, 1790):
            return cap.CaptureRefused('The server no longer has the log the flow stopped at (it was purged, or the server was replaced).')
    return cap.CaptureRefused('The server refused the request (%s). Nothing further was changed.' % type(error).__name__)


def setup(app, owner, store, flow, resolved) -> dict[str, Any]:
    from .etl_routes import target_columns
    from .host import open_side
    d = flow['definition']
    provider, route, engine, _schema = resolved
    if flow['log'] is not None:
        raise cap.CaptureRefused('The log is already set up for this flow.')
    if flow['state'] == 'unknown':
        raise cap.CaptureRefused('The last delivery of this flow has an unknown outcome. Look at the sink and settle it first.')
    _e, table_columns = target_columns(app, owner, d['source'])
    schema_list = cap.schema_of(table_columns, d['columns'], d['key'])
    with open_side(provider, route, engine, None, writing=False) as endpoint:
        found = look(endpoint, engine, d['source']['table'], d['key'])
        endpoint.end('rollback')
    why = bl.tracked_refusal(found['info'], [c['name'] for c in schema_list])
    if why:
        raise cap.CaptureRefused(why)
    try:
        with dump(provider, route, engine, found['file'], found['position'], found['server_id']) as probe:   # the account and the connection are proved before anything is recorded
            for _raw in probe.raw_events():
                break
    except cap.CaptureRefused:
        raise
    except Exception as error:  # noqa: BLE001
        raise _refused(error) from None
    position = '%s:%d' % (found['file'], found['position'])
    log = {'kind': 'binlog', 'engine': engine, 'file': found['file'], 'pos': found['position'], 'lsn': position, 'database': found['database'], 'identity': found['identity'],
           'columns': _compact(found['info']), 'pending': False}
    store.log_ready(owner, flow['id'], log, schema_list)
    return {'state': 'ready', 'position': position, 'note': 'The log is followed from %s. What the table holds now is not an event; changes from now on are. Nothing was created on the server. '
            'Keep passes running: the server removes old binary-log files, and a flow whose file is gone must be set up again.' % position}


def teardown(app, owner, store, flow) -> dict[str, Any]:
    if flow['log'] is None:
        raise cap.CaptureRefused('This flow has no log.')
    if flow['state'] == 'unknown':
        raise cap.CaptureRefused('The last delivery of this flow has an unknown outcome. Look at the sink and settle it first.')
    store.log_clear(owner, flow['id'], 'The log was removed. Set it up again to follow changes from then on.')
    return {'state': 'new', 'note': 'The flow no longer follows the log. Nothing was on the server to remove. Events already kept stay.'}


def read(app, owner, store, flow, resolved) -> dict[str, Any]:
    """One pass: the whole transactions after the saved position become events, and the position moves with them in one store transaction."""
    from .host import open_side
    d = flow['definition']
    log = flow['log']
    if log is None or log.get('pending'):
        raise cap.CaptureRefused('Set the log up first, so the flow has somewhere to read from.')
    provider, route, engine, _schema = resolved
    names = [c['name'] for c in flow['schema']]
    table = d['source']['table']
    try:
        with open_side(provider, route, engine, None, writing=False) as endpoint:
            found = look(endpoint, engine, table, d['key'])
            endpoint.end('rollback')
    except cap.CaptureRefused as error:
        if 'no table' in str(error):
            return _stop(store, owner, flow, {'dropped': True}, 'The table is gone.')
        raise
    if found['identity'] != log['identity']:
        return _stop(store, owner, flow, {'server': 'changed'}, 'This is not the server the log was set up on.')
    if _compact(found['info']) != log['columns']:
        return _stop(store, owner, flow, {'columns': [c['name'] for c in found['info']]}, "The table's columns changed.")
    start = (log['file'], int(log['pos']))
    try:
        with dump(provider, route, engine, start[0], start[1], found['server_id']) as source:
            try:
                events, (file_name, position), kept, more = bl.events_from(source.events(), start=start, schema=found['database'], table=table, info=found['info'], names=names,
                                                                          key=d['key'], limit=MAX_EVENTS_PER_PASS)
            except LogStop as stop:
                return _stop(store, owner, flow, stop.change, str(stop))
    except cap.CaptureRefused:
        raise
    except Exception as error:  # noqa: BLE001
        refusal = _refused(error)
        if 'no longer has' in str(refusal):
            return _stop(store, owner, flow, {'purged': start[0]}, str(refusal))
        raise refusal from None
    made = {'from_seq': flow['last_seq'], 'to_seq': flow['last_seq']}
    moved = (file_name, position) != start
    if kept or moved:
        text = '%s:%d' % (file_name, position)
        made = store.record_log(owner, flow['id'], {**log, 'file': file_name, 'pos': position, 'lsn': text}, events, kept)
    return {'state': 'captured', 'rows_seen': kept, 'events': len(events), 'from_seq': made['from_seq'], 'to_seq': made['to_seq'], 'more': more, 'position': '%s:%d' % (file_name, position),
            'delivery': {'state': 'none', 'delivered': 0}}


def _stop(store, owner, flow, change, note: str) -> dict[str, Any]:
    store.stop(owner, flow['id'], change, note)
    return {'state': 'stopped', 'change': change, 'events': 0, 'note': '%s The flow stopped.' % note}
