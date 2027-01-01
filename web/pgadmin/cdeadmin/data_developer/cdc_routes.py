##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Routes of the Change capture page (docs/DATA_DEVELOPER.md DD-CDC): ``/cdeadmin/data_developer/cdc/...``.

Saving, listing and reading events need only the sign-in. Taking a baseline, a pass, a delivery, a replay and settling need ``dd.cdc.run`` (a proposed key): they read the source and, with a
sink, write to it with the person's own access. A pass is started by a person; capturing on a schedule while Studio is locked is not built.
"""

from __future__ import annotations

import json
import time
from decimal import Decimal
from typing import Any, Mapping

from . import cdc_capture as cap, cdc_store
from .etl_routes import read_table, target_columns

RUN = 'dd.cdc.run'
DELIVER_AT_A_TIME = 5000


def write_events(app, user_id, sink: Mapping[str, Any], engine: str, schema: list, key: list, events: list) -> dict:
    """Apply the events to the sink table in one transaction: ``{'outcome': ok|failed|unknown, 'error'}``. Replaced in tests."""
    from .copier import _failure
    from .host import MaskedCopyRefused, open_side, require_transactional
    from .move_import import convert
    from .routes import _resolver
    types = {c['name'].lower(): c['type'] for c in schema}
    plan = cap.apply_plan(events, key)
    try:
        provider, route, found, sch = _resolver(app, user_id)(sink['side'], True)
        if found != engine:
            raise cap.CaptureRefused('The sink changed engine since the check.')
        opened = open_side(provider, route, found, sch, writing=True)
        endpoint = opened.__enter__()
    except MaskedCopyRefused as error:
        raise cap.CaptureRefused(str(error)) from None
    except cap.CaptureRefused:
        raise
    except Exception:  # noqa: BLE001
        raise cap.CaptureRefused('The sink could not be opened for writing. Nothing was written.') from None
    try:
        try:
            require_transactional(endpoint, found, [sink['table']])
        except MaskedCopyRefused as error:
            raise cap.CaptureRefused(str(error)) from None
        try:
            cursor = endpoint.cursor()
            plain = type(endpoint.connection).__module__.startswith('sqlite3')                     # sqlite3 binds no Decimal
            try:
                table = endpoint.table(sink['table'])
                for action, values in plan:
                    if action == 'delete':
                        names = list(values)
                        cursor.execute('DELETE FROM %s WHERE %s' % (table, ' AND '.join('%s = %s' % (endpoint.name(n), endpoint.placeholders(1)) for n in names)),
                                       tuple(values[n] for n in names))
                    else:
                        names = list(values)
                        row = []
                        for n in names:
                            got, why = convert(values[n], schema_type(types, n), True)
                            if why:
                                raise cap.CaptureRefused('A value of %s does not fit the sink column: %s' % (n, why))
                            row.append(str(got) if plain and isinstance(got, Decimal) else got)
                        cursor.execute('INSERT INTO %s (%s) VALUES (%s)' % (table, ', '.join(endpoint.name(n) for n in names), endpoint.placeholders(len(names))), tuple(row))
            finally:
                endpoint.release(cursor)
        except cap.CaptureRefused:
            endpoint.end('rollback')
            raise
        except Exception as error:  # noqa: BLE001
            try:
                endpoint.end('rollback')
            except Exception:  # noqa: BLE001
                return {'outcome': 'unknown', 'error': {'error_type': 'RollbackNotConfirmed'}}
            return {'outcome': 'failed', 'error': {**_failure(error), 'message': str(error)[:300]}}
        try:
            endpoint.end('commit')
        except Exception:  # noqa: BLE001 - a commit that did not answer may have happened
            return {'outcome': 'unknown', 'error': {'error_type': 'CommitNotConfirmed'}}
        return {'outcome': 'ok', 'error': None}
    finally:
        try:
            opened.__exit__(None, None, None)
        except Exception:  # noqa: BLE001
            pass


def schema_type(types: Mapping[str, str], name: str) -> str:
    return types.get(name.lower(), 'text')


def read_flow_source(app, owner, flow):
    d = flow['definition']
    engine, columns, rows, truncated = read_table(app, owner, d['source'], cap.MAX_ROWS)
    if truncated:
        raise cap.CaptureRefused('%s holds more than %d rows, more than a pass reads. Capture a smaller table, or a view of part of it.' % (d['source']['table'], cap.MAX_ROWS))
    _e, table_columns = target_columns(app, owner, d['source'])
    return engine, columns, rows, table_columns


def project(columns, rows, names):
    index = [list(columns).index(n) for n in names]
    return [[r[i] for i in index] for r in rows]


def deliver_events(app, owner, flow, store, events, advance):
    """Apply events to the sink. Returns the delivery result; an unknown outcome marks the flow unknown."""
    d = flow['definition']
    if not d['sink'] or not events:
        return {'state': 'none', 'delivered': 0}
    sink_engine, sink_columns = target_columns(app, owner, d['sink'])
    by = {c['name'].lower(): c for c in sink_columns}
    missing = [c['name'] for c in flow['schema'] if c['name'].lower() not in by]
    if missing:
        raise cap.CaptureRefused('The sink table has no column %s.' % missing[0])
    schema = [{'name': by[c['name'].lower()]['name'], 'type': by[c['name'].lower()]['type']} for c in flow['schema']]
    rename = {c['name']: by[c['name'].lower()]['name'] for c in flow['schema']}
    key = [rename[k] for k in d['key']]
    mapped = [{**e, 'key': e['key'], 'before': e['before'], 'after': {rename[k]: v for k, v in e['after'].items()} if e['after'] else None} for e in events]
    done = write_events(app, owner, d['sink'], sink_engine, schema, key, mapped)
    from pgadmin.cdeadmin.workspace import activity_hooks
    if done['outcome'] == 'ok':
        if advance:
            store.delivered(owner, flow['id'], events[-1]['seq'])
        return {'state': 'delivered', 'delivered': len(events)}
    if done['outcome'] == 'unknown':
        store.mark_unknown(owner, flow['id'], 'A delivery to the sink did not confirm (%s). Look at the sink, then settle it.' % done['error'].get('error_type'))
        activity_hooks.capture_finished(owner, 'unknown')
        return {'state': 'unknown', 'delivered': None, 'error': done['error']}
    activity_hooks.capture_finished(owner, 'failed')
    return {'state': 'failed', 'delivered': 0, 'error': done['error']}


def capture_pass(app, owner, store, flow) -> dict[str, Any]:
    """A pass, and then what the attention feed should say about the flow (a stop, an unknown delivery, a log falling behind)."""
    from . import dd_attention
    result = None
    try:
        result = _capture_pass(app, owner, store, flow)
        return result
    finally:
        dd_attention.sync_flow(app, owner, store.flow(owner, flow['id']), result)


def _capture_pass(app, owner, store, flow) -> dict[str, Any]:
    """One capture pass, and (with a sink) delivery of the pending events. A compare flow reads the table and compares it with the saved snapshot; a log flow reads the server's change log
    (``cdc_log``). The caller has checked who may and the typed name."""
    d = flow['definition']
    log = d.get('method') == 'log'
    if flow['state'] == 'new':
        raise cap.CaptureRefused('Set the log up first, so the flow has somewhere to read from.' if log else 'Take a baseline first, so the pass knows what the table held.')
    if flow['state'] == 'stopped':
        raise cap.CaptureRefused(('This flow stopped on a change the log showed. Remove the log and set it up again.' if log else 'This flow stopped on a change to the table\'s columns. Choose what to do with it first.'))
    if flow['state'] == 'unknown':
        raise cap.CaptureRefused('The last delivery of this flow has an unknown outcome. Look at the sink and settle it first.')
    started = time.monotonic()
    result = log_read(app, owner, store, flow) if log else compare_read(app, owner, store, flow)
    if result['state'] == 'stopped':
        return result
    if d['sink']:
        fresh = store.flow(owner, flow['id'])
        pending = store.events(owner, flow['id'], after=fresh['delivered_seq'], limit=DELIVER_AT_A_TIME)
        result['delivery'] = deliver_events(app, owner, fresh, store, pending, True)
    from pgadmin.cdeadmin.workspace import activity_hooks
    if result['delivery']['state'] not in ('unknown', 'failed'):
        activity_hooks.capture_finished(owner, 'ok', duration_ms=int((time.monotonic() - started) * 1000))
    return result


def log_read(app, owner, store, flow) -> dict[str, Any]:
    from . import cdc_log
    return cdc_log.read(app, owner, store, flow)


def compare_read(app, owner, store, flow) -> dict[str, Any]:
    """Read the table, compare it with the saved snapshot, keep the events and move the snapshot on."""
    d = flow['definition']
    _e, columns, rows, table_columns = read_flow_source(app, owner, flow)
    current = cap.schema_of(table_columns, d['columns'], d['key'])
    change = cap.schema_change(flow['schema'], current, bool(d['columns']))
    if change:
        store.stop(owner, flow['id'], change, 'The table\'s columns changed.')
        return {'state': 'stopped', 'change': change, 'events': 0, 'note': 'The columns of the table changed, so the flow stopped. Choose Add, Ignore or leave it stopped.'}
    names = [c['name'] for c in current]
    before = store.snapshot(owner, flow['id'])
    after = cap.snapshot(names, project(columns, rows, names), d['key'])
    events = cap.compare(names, before or {}, after, d['key'])
    made = store.record_pass(owner, flow['id'], after, len(rows), events)
    return {'state': 'captured', 'rows_seen': len(rows), 'events': len(events), 'from_seq': made['from_seq'], 'to_seq': made['to_seq'], 'delivery': {'state': 'none', 'delivered': 0}}


def init_app(app) -> None:
    from flask import Blueprint, jsonify, request
    from flask_security import current_user
    from pgadmin.user_login_check import pga_login_required

    if 'cdeadmin_cdc' in app.blueprints:
        return
    api = Blueprint('cdeadmin_cdc', __name__)
    base = '/cdeadmin/data_developer/cdc'

    def holds(permission):
        check = getattr(current_user, 'has_permission', None)
        try:
            return bool(check(permission)) if callable(check) else False
        except Exception:  # noqa: BLE001
            return False

    def guarded(action):
        data = request.get_json(silent=True)
        data = data if isinstance(data, dict) else {}
        try:
            made = action(data, int(current_user.id), cdc_store.shared_store())
            if data.get('id'):                                                                                         # whatever the call did, the feed says what is true of the flow now
                from . import dd_attention
                owner, store = int(current_user.id), cdc_store.shared_store()
                dd_attention.sync_flow(app, owner, store.flow(owner, str(data['id'])), flow_id=str(data['id']))
            return jsonify(success=1, data=made)
        except (cap.CaptureRefused, cdc_store.StoreRefused) as error:
            return jsonify(success=0, errormsg=str(error)), 400

    def need():
        if not holds(RUN):
            raise cap.CaptureRefused('You do not have the permission this needs (%s).' % RUN)

    def load(store, owner, data):
        flow = store.flow(owner, str(data.get('id') or ''))
        if flow is None:
            raise cap.CaptureRefused('That capture flow was not found.')
        return flow

    def read_source(owner, flow):
        return read_flow_source(app, owner, flow)

    def deliver(owner, flow, store, events, advance):
        return deliver_events(app, owner, flow, store, events, advance)

    @api.route(base + '/flows', methods=['POST'])
    @pga_login_required
    def flows():
        return guarded(lambda data, owner, store: {'items': [{**f, 'definition': {'name': f['definition']['name']}, 'pending': f['last_seq'] - f['delivered_seq'] if f['definition']['sink'] else 0}
                                                              for f in store.flows(owner)], 'can_run': holds(RUN)})

    @api.route(base + '/get', methods=['POST'])
    @pga_login_required
    def get():
        def work(data, owner, store):
            flow = load(store, owner, data)
            return {**flow, 'passes': store.passes(owner, flow['id'])}
        return guarded(work)

    @api.route(base + '/save', methods=['POST'])
    @pga_login_required
    def save():
        return guarded(lambda data, owner, store: store.save(owner, cap.validate(data.get('flow')), str(data['id']) if data.get('id') else None))

    @api.route(base + '/delete', methods=['POST'])
    @pga_login_required
    def delete():
        return guarded(lambda data, owner, store: {'deleted': store.delete(owner, str(data.get('id') or ''))})

    @api.route(base + '/baseline', methods=['POST'])
    @pga_login_required
    def baseline():
        """Read the table now and keep it as the starting point: what is there is not an event; changes from here on are."""
        def work(data, owner, store):
            need()
            flow = load(store, owner, data)
            if flow['definition'].get('method') == 'log':
                raise cap.CaptureRefused('A log flow has no baseline: set the log up, and it follows changes from then on.')
            _e, columns, rows, table_columns = read_source(owner, flow)
            d = flow['definition']
            schema = cap.schema_of(table_columns, d['columns'], d['key'])
            names = [c['name'] for c in schema]
            snap = cap.snapshot(names, project(columns, rows, names), d['key'])
            made = store.baseline(owner, flow['id'], schema, snap, len(rows), 'baseline')
            return {'rows': len(rows), 'position': made['last_seq'], 'columns': names, 'note': 'Changes from now on are captured. The %d rows already there are not events.' % len(rows)}
        return guarded(work)

    @api.route(base + '/pass', methods=['POST'])
    @pga_login_required
    def run_pass():
        """One capture pass: compare the table with the saved snapshot, keep the events, move the snapshot on, and (with a sink) deliver the pending events."""
        def work(data, owner, store):
            need()
            flow = load(store, owner, data)
            d = flow['definition']
            if d['sink'] and str(data.get('typed') or '') != d['sink']['label']:
                raise cap.CaptureRefused('Type the name of the sink database exactly to confirm: %s.' % d['sink']['label'])
            return capture_pass(app, owner, store, flow)
        return guarded(work)

    def need_source_name(flow, data):
        label = flow['definition']['source']['label']
        if str(data.get('typed') or '') != label:
            raise cap.CaptureRefused('Type the name of the source database exactly to confirm: %s.' % label)

    @api.route(base + '/log/setup', methods=['POST'])
    @pga_login_required
    def log_setup():
        """Create the publication and the slot on the source server for a log flow."""
        def work(data, owner, store):
            from . import cdc_log
            need()
            flow = load(store, owner, data)
            need_source_name(flow, data)
            return cdc_log.setup(app, owner, store, flow)
        return guarded(work)

    @api.route(base + '/log/teardown', methods=['POST'])
    @pga_login_required
    def log_teardown():
        """Remove the slot and the publication from the source server. Kept events stay."""
        def work(data, owner, store):
            from . import cdc_log
            need()
            flow = load(store, owner, data)
            need_source_name(flow, data)
            return cdc_log.teardown(app, owner, store, flow)
        return guarded(work)

    @api.route(base + '/decide', methods=['POST'])
    @pga_login_required
    def decide():
        """A stopped flow: ``add`` takes the table's columns as they are now (a new baseline, no events for it), ``ignore`` keeps capturing the columns tracked (only when columns were added)."""
        def work(data, owner, store):
            need()
            flow = load(store, owner, data)
            d = flow['definition']
            if flow['state'] != 'stopped':
                raise cap.CaptureRefused('This flow has not stopped on a change to the columns.')
            if d.get('method') == 'log':
                raise cap.CaptureRefused('A log flow cannot go on past what the log showed. Remove the log and set it up again.')
            choice = data.get('choice')
            _e, columns, rows, table_columns = read_source(owner, flow)
            if choice == 'add':
                schema = cap.schema_of(table_columns, d['columns'], d['key'])
                names = [c['name'] for c in schema]
                store.baseline(owner, flow['id'], schema, cap.snapshot(names, project(columns, rows, names), d['key']), len(rows), 'schema change accepted')
                return {'state': 'ready', 'note': 'The columns are now %s. The table was read again as the new starting point; the change itself is not an event.' % ', '.join(names)}
            if choice == 'ignore':
                current = cap.schema_of(table_columns, d['columns'], d['key'])
                change = cap.schema_change(flow['schema'], current, bool(d['columns']))
                if change and (change['removed'] or change['retyped']):
                    raise cap.CaptureRefused('A tracked column was removed or changed type, so the flow cannot keep going on the old columns. Choose Add, or leave it stopped.')
                store.ignore_new(owner, flow['id'], {**d, 'columns': [c['name'] for c in flow['schema']]})
                return {'state': 'ready', 'note': 'The new columns are ignored; the flow keeps the columns it tracked.'}
            raise cap.CaptureRefused('Choose Add or Ignore, or leave the flow stopped.')
        return guarded(work)

    @api.route(base + '/events', methods=['POST'])
    @pga_login_required
    def events():
        def work(data, owner, store):
            flow = load(store, owner, data)
            got = store.events(owner, flow['id'], after=int(data.get('after') or 0), upto=int(data['upto']) if data.get('upto') else None, limit=int(data.get('limit') or 200))
            return {'items': got, 'first_seq': flow['first_seq'], 'last_seq': flow['last_seq'], 'delivered_seq': flow['delivered_seq']}
        return guarded(work)

    @api.route(base + '/export', methods=['POST'])
    @pga_login_required
    def export():
        """The events of a range as lines of JSON, one event a line."""
        def work(data, owner, store):
            flow = load(store, owner, data)
            got = store.events(owner, flow['id'], after=int(data.get('after') or 0), upto=int(data['upto']) if data.get('upto') else None, limit=5000)
            text = ''.join(json.dumps({'seq': e['seq'], 'kind': e['kind'], 'key': dict(zip(flow['definition']['key'], e['key'])), 'before': e['before'], 'after': e['after'], 'captured_at': e['captured_at']}, sort_keys=True) + '\n' for e in got)
            return {'filename': '%s-%d-%d.jsonl' % (''.join(c if c.isalnum() or c in '-_' else '_' for c in flow['name'])[:60], got[0]['seq'] if got else 0, got[-1]['seq'] if got else 0), 'text': text, 'events': len(got)}
        return guarded(work)

    @api.route(base + '/deliver', methods=['POST'])
    @pga_login_required
    def deliver_pending():
        """Deliver the events the sink does not hold yet (after a failed delivery, or after the sink was added)."""
        def work(data, owner, store):
            need()
            flow = load(store, owner, data)
            d = flow['definition']
            if not d['sink']:
                raise cap.CaptureRefused('This flow has no sink.')
            if flow['state'] == 'unknown':
                raise cap.CaptureRefused('The last delivery of this flow has an unknown outcome. Look at the sink and settle it first.')
            if str(data.get('typed') or '') != d['sink']['label']:
                raise cap.CaptureRefused('Type the name of the sink database exactly to confirm: %s.' % d['sink']['label'])
            pending = store.events(owner, flow['id'], after=flow['delivered_seq'], limit=DELIVER_AT_A_TIME)
            return deliver(owner, flow, store, pending, True)
        return guarded(work)

    @api.route(base + '/replay', methods=['POST'])
    @pga_login_required
    def replay():
        """Apply a bounded range of kept events to the sink again. Applying is by key, so the sink ends as it would have; the delivered position does not move."""
        def work(data, owner, store):
            need()
            flow = load(store, owner, data)
            d = flow['definition']
            if not d['sink']:
                raise cap.CaptureRefused('This flow has no sink.')
            if flow['state'] == 'unknown':
                raise cap.CaptureRefused('The last delivery of this flow has an unknown outcome. Look at the sink and settle it first.')
            lo, hi = int(data.get('after') or 0), int(data.get('upto') or 0)
            if hi <= lo or hi - lo > DELIVER_AT_A_TIME:
                raise cap.CaptureRefused('Choose a range of at most %d events, from after one event number up to another.' % DELIVER_AT_A_TIME)
            if lo + 1 < flow['first_seq']:
                raise cap.CaptureRefused('Events before number %d have been removed; the range cannot start earlier.' % flow['first_seq'])
            if str(data.get('typed') or '') != d['sink']['label']:
                raise cap.CaptureRefused('Type the name of the sink database exactly to confirm: %s.' % d['sink']['label'])
            got = store.events(owner, flow['id'], after=lo, upto=hi, limit=DELIVER_AT_A_TIME)
            return deliver(owner, flow, store, got, False)
        return guarded(work)

    @api.route(base + '/settle', methods=['POST'])
    @pga_login_required
    def settle():
        """After looking at the sink: ``delivered_seq`` is the last event it holds; leave it out and the pending events are delivered again on the next delivery."""
        def work(data, owner, store):
            need()
            flow = load(store, owner, data)
            seq = data.get('delivered_seq')
            return {'settled': store.settle(owner, flow['id'], int(seq) if seq is not None else None)}
        return guarded(work)

    app.register_blueprint(api)
