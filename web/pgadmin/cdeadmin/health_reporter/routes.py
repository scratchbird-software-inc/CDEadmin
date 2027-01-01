##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""The Health Reporter status routes (docs/HEALTH_REPORTER.md 5.6), ``/cdeadmin/health/...``, for signed-in users.

The status routes are read-only: the Status surface shows what the engine has kept in ``health.fdb`` and runs nothing. Importing and exporting a
configuration (HR-NAG-IMP-01, IMP-03) need ``hr.config.import`` (docs/PERMISSION_REGISTER.md, key proposed, not yet approved by the owner); an
administrator holds it. An import never switches on command execution, which stays off until an administrator enables it (HR-D9). Running the
checks is still the command-line command.
"""

from __future__ import annotations

import io
import os
import time
import zipfile

from . import config_views, hierarchy, reports, export, model, nagios_resolve, status_views
from .commands import read_configuration
from .nagios_parse import Definition
from .store import HealthStore

IMPORT = 'hr.config.import'
EDIT = 'hr.config.edit'
SWITCHES = 'hr.control.switches'
ACKNOWLEDGE, DOWNTIME, CHECK_NOW = 'hr.control.acknowledge', 'hr.control.downtime', 'hr.control.check_now'
PASSIVE = 'hr.control.passive'
PASSIVE_STATES = ('OK', 'WARNING', 'CRITICAL', 'UNKNOWN', 'UP', 'DOWN', 'UNREACHABLE')
MAX_FINDINGS = 500


def control_state(store, now=None):
    """What has been done about problems: acknowledgements, comments and downtime (HR-NAG-CTL)."""
    now = time.time() if now is None else now
    return {'acks': store.acknowledgements(), 'comment_counts': store.comment_counts(), 'downtimes': store.downtimes(now), 'all_downtimes': store.downtimes(), 'switches': store.switches()}


def load(store):
    """``(configuration, saved states, resolved objects)`` as the store holds them now."""
    definitions, main = store.configuration()
    resolved = nagios_resolve.resolve(definitions)
    options = {name: value for name, value, _line in (main.options if main else [])}
    config = model.build(resolved, options)
    config.commands = {name: (line, place) for name, (line, place) in config.commands.items()}
    return config, store.states(), resolved, bool(definitions)


def _register_attachment_owners():
    """The items of Health Reporter that may carry attachments (HR-ATT-01): hosts, services, and host and service groups. The owner id is the object's key, or the group's name."""
    from pgadmin.cdeadmin import attachments_api

    def exists_check(kind):
        def exists(owner_id):
            store = HealthStore()
            try:
                config, _saved, resolved, _has = load(store)
                if kind in ('host', 'service'):
                    found = config.checks.get(owner_id)
                    return found is not None and found.kind == kind
                return owner_id in status_views.groups_of(resolved).get(kind.replace('group', ''), {})
            finally:
                store.close()
        return exists
    for kind in ('host', 'service', 'hostgroup', 'servicegroup'):
        attachments_api.register_owner('hr.%s' % kind, exists_check(kind))

    def place_exists(owner_id):
        store = HealthStore()
        try:
            return any(p['id'] == owner_id for p in store.places())
        finally:
            store.close()
    attachments_api.register_owner('hr.place', place_exists)


def init_app(app) -> None:
    from flask import Blueprint, Response, jsonify, request
    from flask_security import current_user
    from pgadmin.user_login_check import pga_login_required

    if 'cdeadmin_health' in app.blueprints:
        return
    api = Blueprint('cdeadmin_health', __name__)
    base = '/cdeadmin/health'

    def with_store(work):
        store = HealthStore()
        try:
            return work(store)
        finally:
            store.close()

    @api.route(base + '/status', methods=['GET'])
    @pga_login_required
    def status():
        def work(store):
            config, saved, resolved, has_config = load(store)
            answer = status_views.build(config, saved, resolved, control=control_state(store))
            answer['configured'] = has_config
            return answer
        return jsonify(success=1, data=with_store(work))

    @api.route(base + '/detail/<path:key>', methods=['GET'])
    @pga_login_required
    def detail(key):
        def work(store):
            config, saved, _resolved, _has = load(store)
            return status_views.detail(config, saved, store, key, control=control_state(store))
        found = with_store(work)
        if found is None:
            return jsonify(success=0, errormsg='There is no host or service %s.' % key, code='not_found'), 404
        return jsonify(success=1, data=found)

    def allowed(permission=IMPORT):
        check = getattr(current_user, 'has_permission', None)
        try:
            return bool(check(permission)) if callable(check) else False
        except Exception:  # noqa: BLE001
            return False

    def refuse(permission=IMPORT):
        return jsonify(success=0, errormsg='You do not have the permission this needs (%s).' % permission, code='forbidden'), 403

    @api.route(base + '/import', methods=['POST'])
    @pga_login_required
    def import_configuration():
        """Read a Nagios main configuration from a path on this machine. ``apply`` false (the default) is a preview and keeps nothing."""
        if not allowed():
            return refuse()
        data = request.get_json(silent=True) or {}
        path = str(data.get('path') or '').strip()
        apply = data.get('apply') is True
        if not path or not os.path.isfile(path):
            return jsonify(success=0, errormsg='There is no file at that path on this machine.', code='no_file'), 400
        store = HealthStore() if apply else None
        try:
            findings, counts = read_configuration(path, store, str(getattr(current_user, 'username', None) or getattr(current_user, 'email', '') or 'user'), time.time())
        except OSError as error:
            return jsonify(success=0, errormsg='The file could not be read: %s' % error.strerror, code='unreadable'), 400
        finally:
            if store is not None:
                store.close()
        shown = [{'severity': f.severity, 'code': f.code, 'message': f.message, 'file': f.file, 'line': f.line, 'object': f.object} for f in findings[:MAX_FINDINGS]]
        return jsonify(success=1, data={'applied': apply, 'counts': counts, 'findings': shown, 'finding_total': len(findings),
                                        'errors': sum(1 for f in findings if f.severity == 'error'), 'warnings': sum(1 for f in findings if f.severity == 'warning')})

    @api.route(base + '/export', methods=['GET'])
    @pga_login_required
    def export_configuration():
        """The kept configuration as Nagios files in one zip. Resource macro values are never held, so never written (HR-NAG-IMP-02)."""
        if not allowed():
            return refuse()
        store = HealthStore()
        try:
            definitions, main = store.configuration()
        finally:
            store.close()
        if not definitions:
            return jsonify(success=0, errormsg='Nothing has been imported, so there is nothing to export.', code='empty'), 404
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, 'w', zipfile.ZIP_DEFLATED) as archive:
            for name, text in export.export_files(definitions, main).items():
                archive.writestr(name, text)
        return Response(buffer.getvalue(), mimetype='application/zip', headers={'Content-Disposition': 'attachment; filename="nagios-configuration.zip"'})

    def who():
        return str(getattr(current_user, 'username', None) or getattr(current_user, 'email', '') or 'user')

    def known(store, key):
        config, saved, _resolved, _has = load(store)
        return config.checks.get(key), saved.get(key)

    def bad(message, code='invalid', status=400):
        return jsonify(success=0, errormsg=message, code=code), status

    @api.route(base + '/control/acknowledge', methods=['POST', 'DELETE'])
    @pga_login_required
    def acknowledge():
        """Acknowledge a problem (HR-NAG-CTL-02), or take the acknowledgement away. A plain one ends when the state changes; a sticky one when it is well again."""
        if not allowed(ACKNOWLEDGE):
            return refuse(ACKNOWLEDGE)
        data = request.get_json(silent=True) or {}
        key = str(data.get('key') or '')

        def work(store):
            check, state = known(store, key)
            if check is None:
                return bad('There is no host or service %s.' % key, 'not_found', 404)
            if request.method == 'DELETE':
                store.clear_acknowledgement(key, who(), time.time())
                return jsonify(success=1, data={'acknowledged': False})
            name = state.state if state and state.state else None
            if name is None or name in ('UP', 'OK'):
                return bad('Only a problem can be acknowledged; %s is not in a problem state.' % key, 'not_a_problem')
            store.acknowledge(key, name, who(), str(data.get('comment') or ''), data.get('sticky') is True, time.time())
            started = None
            try:
                # An acknowledged problem starts an incident (PM-D8): 'health:host:<key>' or 'health:service:<key>' is the alert, so runbooks and the report can find it.
                from pgadmin.cdeadmin.work_store.routes import incident_alert_acknowledged
                from flask import current_app
                from flask_security import current_user as person
                kind, _, rest = key.partition(':')
                severity = 'critical' if name in ('DOWN', 'UNREACHABLE', 'CRITICAL') else 'medium'
                made = incident_alert_acknowledged(current_app, int(person.id), 'health:%s:%s' % (kind, rest), '%s is %s' % (rest, name), severity=severity)
                started = {'incident_id': made['id'], 'created': made['created']} if made else None
            except Exception:  # noqa: BLE001 - the acknowledgement stands
                started = None
            return jsonify(success=1, data={'acknowledged': True, 'incident': started})
        return with_store(work)

    @api.route(base + '/control/comment', methods=['POST', 'DELETE'])
    @pga_login_required
    def comment():
        """Add a comment to a host or service, or remove one (HR-NAG-CTL-03). Uses the acknowledge permission; the register names none for comments yet."""
        if not allowed(ACKNOWLEDGE):
            return refuse(ACKNOWLEDGE)
        data = request.get_json(silent=True) or {}

        def work(store):
            if request.method == 'DELETE':
                store.delete_comment(str(data.get('id') or ''))
                return jsonify(success=1, data={})
            text = str(data.get('text') or '').strip()
            check, _state = known(store, str(data.get('key') or ''))
            if check is None:
                return bad('There is no host or service %s.' % data.get('key'), 'not_found', 404)
            if not text:
                return bad('Write the comment first.')
            return jsonify(success=1, data={'id': store.add_comment(check.key, who(), text, time.time())})
        return with_store(work)

    @api.route(base + '/control/downtime', methods=['POST', 'DELETE'])
    @pga_login_required
    def downtime():
        """Schedule fixed downtime on a host or service, with its child hosts if asked, or cancel one (HR-NAG-CTL-01). Flexible downtime (``flexible`` and ``duration``) waits in its window and starts when the object is first in a problem. The calendar link is not built."""
        if not allowed(DOWNTIME):
            return refuse(DOWNTIME)
        data = request.get_json(silent=True) or {}

        def work(store):
            now = time.time()
            if request.method == 'DELETE':
                ident = str(data.get('id') or '')
                if store.cancel_flexible(ident, who(), now):
                    return jsonify(success=1, data={})
                if not store.cancel_downtime(ident, who(), now):
                    return bad('There is no such downtime, or it is already cancelled.', 'not_found', 404)
                return jsonify(success=1, data={})
            check, _state = known(store, str(data.get('key') or ''))
            if check is None:
                return bad('There is no host or service %s.' % data.get('key'), 'not_found', 404)
            try:
                start, end = float(data.get('start')), float(data.get('end'))
            except (TypeError, ValueError):
                return bad('Give the start and end of the downtime.')
            if end <= start or end <= now:
                return bad('The end must be after the start, and in the future.')
            if end - start > 366 * 86400:
                return bad('Downtime is limited to one year.')
            children = data.get('children') is True and check.kind == 'host'
            if data.get('flexible') is True:
                try:
                    duration = float(data.get('duration'))
                except (TypeError, ValueError):
                    return bad('Give how long the downtime lasts once the problem starts.')
                if duration < 60 or duration > end - start or duration > 366 * 86400:
                    return bad('The duration must be at least a minute and no longer than the window.')
                return jsonify(success=1, data={'id': store.add_flexible_downtime(check.key, start, end, duration, who(), str(data.get('comment') or ''), children, now)})
            return jsonify(success=1, data={'id': store.add_downtime(check.key, start, end, who(), str(data.get('comment') or ''), children, now)})
        return with_store(work)

    @api.route(base + '/control/passive', methods=['POST'])
    @pga_login_required
    def passive():
        """Submit a result for a host or service (HR-NAG-CTL-04): taken in at the next step as if it were the answer to a check; nothing is run. The object's passive switch must be on."""
        if not allowed(PASSIVE):
            return refuse(PASSIVE)
        data = request.get_json(silent=True) or {}
        name = str(data.get('state') or '').upper()
        numbers = {'0': 'OK', '1': 'WARNING', '2': 'CRITICAL', '3': 'UNKNOWN'}

        def work(store):
            check, _state = known(store, str(data.get('key') or ''))
            if check is None:
                return bad('There is no host or service %s.' % data.get('key'), 'not_found', 404)
            result = numbers.get(name, name)
            allowed_here = ('UP', 'DOWN', 'UNREACHABLE') if check.kind == 'host' else ('OK', 'WARNING', 'CRITICAL', 'UNKNOWN')
            if result == 'OK' and check.kind == 'host':
                result = 'UP'
            if result not in allowed_here:
                return bad('A %s result is one of %s.' % (check.kind, ', '.join(allowed_here)))
            return jsonify(success=1, data={'id': store.add_passive(check.key, result, str(data.get('output') or '')[:4000], who(), time.time())})
        return with_store(work)

    SWITCH_NAMES = ('active_checks', 'notifications', 'flap_detection', 'passive_checks', 'event_handlers')

    @api.route(base + '/control/switch', methods=['POST'])
    @pga_login_required
    def switch():
        """Switch active checks, notifications or flap detection on or off for one object, or for all (key ``*``); ``value`` null returns to the configured setting (HR-NAG-CTL-04, HR-D30)."""
        if not allowed(SWITCHES):
            return refuse(SWITCHES)
        data = request.get_json(silent=True) or {}
        key, name, value = str(data.get('key') or ''), str(data.get('name') or ''), data.get('value')
        if name not in SWITCH_NAMES or value not in (True, False, None):
            return bad('Choose a switch and on, off or the configured setting.')

        def work(store):
            if key != '*' and known(store, key)[0] is None:
                return bad('There is no host or service %s.' % key, 'not_found', 404)
            store.set_switch(key, name, value, who(), time.time())
            return jsonify(success=1, data={'restart_needed': False})
        return with_store(work)

    @api.route(base + '/control/switches', methods=['GET'])
    @pga_login_required
    def switches():
        """The global switches and every object whose switch differs from the global one (HR-D30 "Differs from global")."""
        def work(store):
            held = store.switches()
            config, _saved, _resolved, _has = load(store)
            differs = [{'key': key, 'switches': values} for key, values in sorted(held.items()) if key != '*' and key in config.checks]
            return {'global': held.get('*', {}), 'differs': differs, 'can_switch': allowed(SWITCHES)}
        return jsonify(success=1, data=with_store(work))

    @api.route(base + '/control/check', methods=['POST'])
    @pga_login_required
    def check_now():
        """Ask the running engine to check these objects as soon as it can (HR-NAG-CTL-04). The engine takes the request on its next step; nothing runs here."""
        if not allowed(CHECK_NOW):
            return refuse(CHECK_NOW)
        data = request.get_json(silent=True) or {}
        keys = [str(k) for k in (data.get('keys') or [])][:200]

        def work(store):
            config, _saved, _resolved, _has = load(store)
            wanted = [k for k in keys if k in config.checks]
            if not wanted:
                return bad('There is nothing to check.', 'not_found', 404)
            store.request_checks(wanted, who(), time.time())
            return jsonify(success=1, data={'requested': len(wanted)})
        return with_store(work)

    def options_of(main):
        return {name: value for name, value, _line in (main.options if main else [])}

    @api.route(base + '/engine', methods=['GET'])
    @pga_login_required
    def engine_view():
        """Process and performance information, the expected scheduling queue, every comment and every downtime (HR-NAG-VIEW-06)."""
        def work(store):
            config, saved, _resolved, _has = load(store)
            now = time.time()
            answer = status_views.engine_info(config, saved, store, now, store.switches())
            answer['comments'] = store.comments(None, 200)
            answer['downtimes'] = [{**d, 'in_force': d['start'] <= now < d['end']} for d in store.downtimes()] + [{**d, 'in_force': False} for d in store.flexible_downtimes() if d['end'] > now]
            answer['can_comment'] = allowed(ACKNOWLEDGE)
            answer['can_downtime'] = allowed(DOWNTIME)
            return answer
        return jsonify(success=1, data=with_store(work))

    def period():
        """The period a report asks for: ``start`` and ``end`` in seconds, defaulting to the last 24 hours; at most a year."""
        now = time.time()
        try:
            end = float(request.args.get('end') or now)
            start = float(request.args.get('start') or end - 86400)
        except ValueError:
            return None
        return (start, end) if 0 < end - start <= 366 * 86400 else None

    def scoped(store, items):
        """Limit report rows to a point in the containment hierarchy when ``place`` is given (HR-ORG-07)."""
        place = request.args.get('place')
        if not place:
            return items
        config, _saved, _resolved, _has = load(store)
        inside = hierarchy.keys_under(store.places(), store.placements(), place, config)
        return [i for i in items if i['key'] in inside]

    @api.route(base + '/reports/availability', methods=['GET'])
    @pga_login_required
    def report_availability():
        """Time in each state per object, from hard state changes, with scheduled downtime kept apart and unknown time not counted as up (HR-NAG-REP-01)."""
        span = period()
        if span is None:
            return bad('Give a start and an end, at most a year apart.')
        kind = request.args.get('type') if request.args.get('type') in ('host', 'service') else None

        def work(store):
            config, _saved, _resolved, _has = load(store)
            rows = reports.availability(store, config, span[0], span[1], kind)
            place = request.args.get('place')
            if place:
                inside = hierarchy.keys_under(store.places(), store.placements(), place, config)
                rows = [r for r in rows if r['key'] in inside]
            return {'start': span[0], 'end': span[1], 'rows': rows}
        return jsonify(success=1, data=with_store(work))

    @api.route(base + '/reports/alerts', methods=['GET'])
    @pga_login_required
    def report_alerts():
        """Alert history and the summary of it (HR-NAG-REP-04)."""
        span = period()
        if span is None:
            return bad('Give a start and an end, at most a year apart.')

        def work(store):
            items = reports.alerts(store, span[0], span[1], request.args.get('key') or None)
            items = scoped(store, items)
            return {'start': span[0], 'end': span[1], 'items': items[:500], 'total': len(items), 'summary': reports.summary(items)}
        return jsonify(success=1, data=with_store(work))

    @api.route(base + '/reports/events', methods=['GET'])
    @pga_login_required
    def report_events():
        """The event log: everything the engine recorded, newest first (HR-NAG-REP-06)."""
        span = period()
        if span is None:
            return bad('Give a start and an end, at most a year apart.')
        kinds = [k for k in (request.args.get('kinds') or '').split(',') if k] or None

        def work(store):
            items = scoped(store, list(reversed(store.events_between(span[0], span[1], kinds, request.args.get('key') or None, 2000))))
            return {'start': span[0], 'end': span[1], 'items': items[:500], 'total': len(items)}
        return jsonify(success=1, data=with_store(work))

    def hierarchy_view(store):
        config, saved, resolved, _has = load(store)
        answer = status_views.build(config, saved, resolved, control=control_state(store))
        return hierarchy.tree(store.levels(), store.places(), store.placements(), answer['hosts'], answer['services'])

    @api.route(base + '/hierarchy', methods=['GET'])
    @pga_login_required
    def hierarchy_get():
        """The containment hierarchy with its roll-up (HR-ORG-01 to 03). Reading needs only the sign-in."""
        def work(store):
            answer = hierarchy_view(store)
            answer['can_edit'] = allowed(EDIT)
            return answer
        return jsonify(success=1, data=with_store(work))

    @api.route(base + '/hierarchy/levels', methods=['PUT'])
    @pga_login_required
    def hierarchy_levels():
        """The names of the levels, top first (for example organisation, site, rack). A place's level is the name at its depth."""
        if not allowed(EDIT):
            return refuse(EDIT)
        names = [str(n).strip() for n in ((request.get_json(silent=True) or {}).get('names') or [])]
        if any(not n for n in names) or len(names) > 12 or len({n.casefold() for n in names}) != len(names):
            return bad('Give each level a different name; up to 12 levels.')
        with_store(lambda store: store.set_levels(names))
        return jsonify(success=1, data={})

    @api.route(base + '/hierarchy/place', methods=['POST'])
    @pga_login_required
    def hierarchy_add():
        if not allowed(EDIT):
            return refuse(EDIT)
        data = request.get_json(silent=True) or {}
        parent, name = data.get('parent') or None, str(data.get('name') or '').strip()

        def work(store):
            why = hierarchy.refusal(store.places(), None, name, parent)
            if why:
                return bad(why)
            return jsonify(success=1, data={'id': store.add_place(name, parent)})
        return with_store(work)

    @api.route(base + '/hierarchy/place/<ident>', methods=['PUT', 'DELETE'])
    @pga_login_required
    def hierarchy_change(ident):
        """Rename or move a place, or remove it (only when nothing is below it; what was placed in it becomes unplaced)."""
        if not allowed(EDIT):
            return refuse(EDIT)
        data = request.get_json(silent=True) or {}

        def work(store):
            places = store.places()
            current = next((p for p in places if p['id'] == ident), None)
            if current is None:
                return bad('There is no such place.', 'not_found', 404)
            if request.method == 'DELETE':
                if any(p['parent'] == ident for p in places):
                    return bad('Remove or move what is below it first.')
                store.delete_place(ident)
                return jsonify(success=1, data={})
            name = str(data['name']).strip() if 'name' in data else None
            parent = (data.get('parent') or None) if 'parent' in data else False
            why = hierarchy.refusal(places, ident, name if name is not None else current['name'], current['parent'] if parent is False else parent)
            if why:
                return bad(why)
            store.update_place(ident, name, parent)
            return jsonify(success=1, data={})
        return with_store(work)

    @api.route(base + '/hierarchy/place/<ident>/objects', methods=['POST'])
    @pga_login_required
    def hierarchy_place_objects(ident):
        """Put hosts in a place, or (``ident`` is ``-``) take them out of any place. A host is in one place; groups and parents are unaffected (HR-ORG-04)."""
        if not allowed(EDIT):
            return refuse(EDIT)
        keys = [str(k) for k in ((request.get_json(silent=True) or {}).get('keys') or [])][:500]

        def work(store):
            config, _saved, _resolved, _has = load(store)
            hosts = [k for k in keys if k in config.checks and config.checks[k].kind == 'host']
            if not hosts:
                return bad('Choose hosts to place.')
            if ident != '-' and not any(p['id'] == ident for p in store.places()):
                return bad('There is no such place.', 'not_found', 404)
            store.place_objects(None if ident == '-' else ident, hosts)
            return jsonify(success=1, data={'placed': len(hosts)})
        return with_store(work)

    @api.route(base + '/notifications', methods=['GET'])
    @pga_login_required
    def notifications():
        """Who the engine decided to tell, and who it kept quiet and why (HR-NAG-NOT-05). Only the tray channel exists; each row says whether it was delivered."""
        key = request.args.get('key') or None
        return jsonify(success=1, data=with_store(lambda store: {'items': store.notifications(200, key), 'channels': ['tray']}))

    @api.route(base + '/config', methods=['GET'])
    @pga_login_required
    def config_summary():
        """Counts by kind and the findings of checking the configuration (HR-NAG-CFG-15, HR-NAG-VIEW-07). Reading needs only the sign-in."""
        def work(store):
            definitions, main = store.configuration()
            _resolved, found = config_views.all_findings(definitions, options_of(main))
            return {'counts': config_views.counts(definitions), 'findings': [config_views.finding_dict(f) for f in found[:MAX_FINDINGS]], 'finding_total': len(found),
                    'errors': sum(1 for f in found if f.severity == 'error'), 'warnings': sum(1 for f in found if f.severity == 'warning'), 'can_edit': allowed(EDIT)}
        return jsonify(success=1, data=with_store(work))

    @api.route(base + '/config/options', methods=['GET'])
    @pga_login_required
    def config_options():
        """The main-configuration options (HR-NAG-CFG-14): each with its fate, what is set, and whether the engine reads it."""
        def work(store):
            _definitions, main = store.configuration()
            return {'items': config_views.options_view(main), 'can_edit': allowed(EDIT)}
        return jsonify(success=1, data=with_store(work))

    @api.route(base + '/config/option', methods=['PUT', 'DELETE'])
    @pga_login_required
    def config_option():
        """Set one option the engine reads, or remove it so the default applies. Takes effect when the engine next starts."""
        if not allowed(EDIT):
            return refuse(EDIT)
        data = request.get_json(silent=True) or {}
        name = str(data.get('name') or '')
        if request.method == 'DELETE':
            value, why = None, None if name in config_views.IN_EFFECT else 'The engine does not use %s yet, so it cannot be changed here.' % name
        else:
            value, why = config_views.check_option(name, data.get('value'))
        if why:
            return bad(why)
        with_store(lambda store: store.set_option(name, value))
        return jsonify(success=1, data={'restart_needed': True})

    @api.route(base + '/config/names', methods=['GET'])
    @pga_login_required
    def config_names():
        """The names objects can point at (hosts, commands, time periods, templates...), for the pick-lists of the Configure forms."""
        return jsonify(success=1, data=with_store(lambda store: config_views.names(store.configuration()[0])))

    @api.route(base + '/config/objects', methods=['GET'])
    @pga_login_required
    def config_objects():
        def work(store):
            definitions, _main = store.configuration()
            kind = request.args.get('type') or None
            return {'items': config_views.rows(definitions, kind, request.args.get('templates') == '1')}
        return jsonify(success=1, data=with_store(work))

    @api.route(base + '/config/object/<int:index>', methods=['GET'])
    @pga_login_required
    def config_object(index):
        def work(store):
            definitions, _main = store.configuration()
            return config_views.describe(definitions, nagios_resolve.resolve(definitions), index)
        found = with_store(work)
        if found is None:
            return bad('There is no such object.', 'not_found', 404)
        return jsonify(success=1, data=found)

    def change(plan):
        """Run a change to the definitions. ``plan(definitions, positions)`` returns a refusal, or ``(new definitions, write, answer)``; nothing is written when the
        change would add an error the configuration did not have."""
        if not allowed(EDIT):
            return refuse(EDIT)

        def work(store):
            definitions, main = store.configuration()
            options = options_of(main)
            planned = plan(definitions, store.positions())
            if not isinstance(planned, tuple) or len(planned) != 3:
                return planned
            new_definitions, write, answer = planned
            _r, before = config_views.all_findings(definitions, options)
            _r, after = config_views.all_findings(new_definitions, options)
            fresh = config_views.new_errors(before, after)
            if fresh:
                return jsonify(success=0, errormsg='; '.join(f.message for f in fresh[:5]), code='invalid', findings=[config_views.finding_dict(f) for f in fresh[:20]]), 400
            write(store)
            return jsonify(success=1, data={**answer, 'restart_needed': True})
        return with_store(work)

    def made(kind, attrs):
        return Definition(kind, dict(attrs), {}, 'edited in Studio', 0)

    @api.route(base + '/config/object', methods=['POST'])
    @pga_login_required
    def config_add():
        data = request.get_json(silent=True) or {}
        kind = str(data.get('type') or '')

        def plan(definitions, positions):
            attrs = config_views.clean_attrs(data.get('attrs'))
            if kind not in config_views.TYPES:
                return bad('Choose what to add.')
            if config_views.period_problem(kind, attrs):
                return bad(config_views.period_problem(kind, attrs))
            if not attrs:
                return bad('Fill in at least the name.')
            return definitions + [made(kind, attrs)], (lambda store: store.add_definition(kind, attrs, who(), time.time())), {'index': len(definitions)}
        return change(plan)

    @api.route(base + '/config/object/<int:index>', methods=['PUT', 'DELETE'])
    @pga_login_required
    def config_change(index):
        data = request.get_json(silent=True) or {}

        def plan(definitions, positions):
            if not 0 <= index < len(definitions):
                return bad('There is no such object.', 'not_found', 404)
            rest = definitions[:index] + definitions[index + 1:]
            if request.method == 'DELETE':
                return rest, (lambda store: store.delete_definition(positions[index])), {}
            attrs = config_views.clean_attrs(data.get('attrs'))
            if not attrs:
                return bad('Fill in at least the name.')
            if config_views.period_problem(definitions[index].type, attrs):
                return bad(config_views.period_problem(definitions[index].type, attrs))
            changed = definitions[:index] + [made(definitions[index].type, attrs)] + definitions[index + 1:]
            return changed, (lambda store: store.update_definition(positions[index], attrs)), {'index': index}
        return change(plan)

    @api.route(base + '/config/object/<int:index>/duplicate', methods=['POST'])
    @pga_login_required
    def config_duplicate(index):
        data = request.get_json(silent=True) or {}

        def plan(definitions, positions):
            if not 0 <= index < len(definitions):
                return bad('There is no such object.', 'not_found', 404)
            original = definitions[index]
            name_field = 'name' if original.is_template else nagios_resolve.NAME_ATTRIBUTE.get(original.type, 'service_description')
            new_name = str(data.get('name') or '').strip()
            if not new_name:
                return bad('Give the copy a new name.')
            attrs = dict(original.attrs)
            attrs[name_field] = new_name
            return definitions + [made(original.type, attrs)], (lambda store: store.add_definition(original.type, attrs, who(), time.time())), {'index': len(definitions)}
        return change(plan)

    app.register_blueprint(api)
    _register_attachment_owners()
