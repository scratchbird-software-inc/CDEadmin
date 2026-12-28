##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Setting up, reading and removing the change log of a log-based capture flow (docs/DATA_DEVELOPER.md DD-CDC). The decoding and its rules are in ``cdc_pglog``; this is what the routes and a scheduled pass call.

The three server-side steps (publication, slot, drop) each run in their own transaction on the source, because a slot cannot be created in a transaction that has written. The flow keeps the names
*before* anything is made, so a crash leaves a record to remove them by.
"""

from __future__ import annotations

from typing import Any

from . import cdc_capture as cap, cdc_mylog as my, cdc_pglog as pg
from .etl_routes import target_columns

MAX_EVENTS_PER_PASS = cap.MAX_EVENTS_PER_PASS


def _resolve(app, owner, flow, writing):
    from .host import MaskedCopyRefused
    from .routes import _resolver
    d = flow['definition']
    try:
        return _resolver(app, owner)(d['source']['side'], writing)
    except MaskedCopyRefused as error:
        raise cap.CaptureRefused(str(error)) from None


def _side(app, owner, flow, writing):
    provider, route, engine, schema = _resolve(app, owner, flow, writing)
    if engine != 'postgresql':
        raise cap.CaptureRefused('Log capture is built for PostgreSQL, MySQL and MariaDB. Other engines use the compare method.')
    if not schema:
        raise cap.CaptureRefused('Choose the PostgreSQL schema of the source table.')
    return provider, route, engine, schema


def _open(app, owner, flow, writing):
    from .host import MaskedCopyRefused, open_side
    provider, route, engine, schema = _side(app, owner, flow, writing)
    try:
        return open_side(provider, route, engine, schema, writing=writing), schema
    except MaskedCopyRefused as error:
        raise cap.CaptureRefused(str(error)) from None


def _guard(call):
    """The server's own words can name hosts, users and files: refusals pass, anything else is said plainly."""
    try:
        return call()
    except cap.CaptureRefused:
        raise
    except Exception as error:  # noqa: BLE001
        raise cap.CaptureRefused('The server refused the request (%s). Nothing further was changed.' % type(error).__name__) from None


def setup(app, owner, store, flow) -> dict[str, Any]:
    """Create the publication and the slot for this flow and start it from now: what the table holds is not an event."""
    d = flow['definition']
    if d.get('method') != 'log':
        raise cap.CaptureRefused('This flow compares the table each pass. Change its method to log first.')
    if flow['log'] is not None:
        raise cap.CaptureRefused('The log is already set up for this flow.')
    if flow['state'] == 'unknown':
        raise cap.CaptureRefused('The last delivery of this flow has an unknown outcome. Look at the sink and settle it first.')
    resolved = _resolve(app, owner, flow, False)
    if resolved[2] in my.ENGINES:
        return my.setup(app, owner, store, flow, resolved)
    name = pg.names_for(flow['id'])
    table = d['source']['table']
    _e, table_columns = target_columns(app, owner, d['source'])
    schema_list = cap.schema_of(table_columns, d['columns'], d['key'])
    opened, schema = _open(app, owner, flow, False)
    with opened as endpoint:
        found = _guard(lambda: pg.check_ready(endpoint, schema, table, d['key']))
        already = _guard(lambda: pg.exists(endpoint, name))
        endpoint.end('rollback')
    if already['slot'] or already['publication']:
        raise cap.CaptureRefused('A slot or publication named %s is already on the server. Remove it, or ask the administrator what it is for.' % name)
    log = {'slot': name, 'publication': name, 'lsn': None, 'oids': found['oids'], 'identity': found['identity'], 'schema': schema, 'pending': True}
    store.log_begin(owner, flow['id'], log)                                                              # the names first, so a crash leaves something to remove them by
    try:
        opened, _ = _open(app, owner, flow, True)
        with opened as endpoint:
            _guard(lambda: pg.create_publication(endpoint, name, schema, table))
            endpoint.end('commit')
        opened, _ = _open(app, owner, flow, True)
        with opened as endpoint:
            lsn = _guard(lambda: pg.create_slot(endpoint, name))
            endpoint.end('commit')
    except Exception:
        try:
            teardown_server(app, owner, flow, log)
        except Exception:  # noqa: BLE001
            store.log_begin(owner, flow['id'], log)
            raise cap.CaptureRefused('The log could not be set up, and what was made on the server could not be removed. Use Remove the log to try again.') from None
        store.log_clear(owner, flow['id'], 'The log could not be set up.')
        raise
    log = {**log, 'lsn': lsn, 'pending': False}
    store.log_ready(owner, flow['id'], log, schema_list)
    return {'state': 'ready', 'position': lsn, 'slot': name, 'note': 'The log is followed from %s. What the table holds now is not an event; changes from now on are. The slot holds WAL on the server until it is read: keep passes running, or remove the log.' % lsn}


def teardown_server(app, owner, flow, log) -> None:
    opened, _schema = _open(app, owner, flow, True)
    with opened as endpoint:
        _guard(lambda: pg.drop_slot(endpoint, log['slot']))
        endpoint.end('commit')
    opened, _schema = _open(app, owner, flow, True)
    with opened as endpoint:
        _guard(lambda: pg.drop_publication(endpoint, log['publication']))
        endpoint.end('commit')


def teardown(app, owner, store, flow) -> dict[str, Any]:
    log = flow['log']
    if log is None:
        raise cap.CaptureRefused('This flow has no log on the server.')
    if log.get('kind') == 'binlog':
        return my.teardown(app, owner, store, flow)
    if flow['state'] == 'unknown':
        raise cap.CaptureRefused('The last delivery of this flow has an unknown outcome. Look at the sink and settle it first.')
    teardown_server(app, owner, flow, log)
    store.log_clear(owner, flow['id'], 'The log was removed. Set it up again to follow changes from then on.')
    return {'state': 'new', 'note': 'The slot and the publication were removed from the server. Events already kept stay.'}


def read(app, owner, store, flow) -> dict[str, Any]:
    """One pass over the log: the complete transactions after the saved position become events; the slot is advanced after they are saved."""
    d = flow['definition']
    log = flow['log']
    if log is None or log.get('pending'):
        raise cap.CaptureRefused('Set the log up first, so the flow has somewhere to read from.')
    if log.get('kind') == 'binlog':
        return my.read(app, owner, store, flow, _resolve(app, owner, flow, False))
    opened, schema = _open(app, owner, flow, False)
    with opened as endpoint:
        rows = _guard(lambda: pg.peek(endpoint, log['slot'], log['publication']))
        try:
            transactions = pg.parse(rows)
            after = pg.lsn_value(log['lsn'])
            events, last, kept, more = pg.events_of(transactions, schema=log.get('schema') or schema, table=d['source']['table'], tracked=flow['schema'], oids=log['oids'],
                                                    explicit=bool(d['columns']), key=d['key'], after_lsn=after, limit=MAX_EVENTS_PER_PASS)
        except pg.LogStop as stop:
            endpoint.end('rollback')
            store.stop(owner, flow['id'], stop.change, str(stop))
            return {'state': 'stopped', 'change': stop.change, 'events': 0, 'note': '%s The flow stopped.' % stop}
        more = more or len(rows) >= pg.PEEK_CHANGES
        seen = max([t['end_lsn'] for t in transactions] or [after])
        made = {'from_seq': flow['last_seq'], 'to_seq': flow['last_seq']}
        if kept:
            made = store.record_log(owner, flow['id'], {**log, 'lsn': pg.lsn_text(last)}, events, kept)
        advanced = True
        if seen > after:                                                                                  # a pass that died before advancing finds its transactions again and skips them
            try:
                pg.advance(endpoint, log['slot'], last if more else seen)
                endpoint.end('commit')
            except Exception:  # noqa: BLE001 - the events are saved; the next pass advances
                advanced = False
        lag = _guard(lambda: pg.slot_lag(endpoint, log['slot'])) if advanced else None
        if advanced:
            endpoint.end('rollback')
    result: dict[str, Any] = {'state': 'captured', 'rows_seen': kept, 'events': len(events), 'from_seq': made['from_seq'], 'to_seq': made['to_seq'], 'more': more, 'position': pg.lsn_text(max(last, after)),
                              'delivery': {'state': 'none', 'delivered': 0}}
    if lag is not None:
        result['slot_lag_bytes'] = lag
        if lag > pg.WARN_LAG_BYTES:
            result['warning'] = 'The slot is %d MiB behind and holds that much WAL on the server. Read it more often, or remove the log.' % (lag // (1 << 20))
    if not advanced:
        result['warning'] = 'The events are saved but the slot could not be advanced; the next pass will advance it.'
    return result
