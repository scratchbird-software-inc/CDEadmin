##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""The address a dashboard is read from: what was measured, and the dashboard that shows it, in one answer.

The collector and the stored layout each check who is asking, as they do at their own addresses. If either refuses, nothing is sent."""

from flask import jsonify, request
from flask_babel import gettext
from flask_security import current_user

from pgadmin.user_login_check import pga_login_required
from . import ENGINES, native_statistics, standard
from .panels import plain
from .publication import bind, draft as dashboard_draft, validate_dashboard


def _arguments():
    sid, target = request.args.get('sid'), request.args.get('target_id')
    if target == '' or (target is not None and (len(target) > 255 or sid is None)):
        raise ValueError('Invalid target')
    return None if sid is None else int(sid), target


def definitions(app, host, engine):
    """The stored layouts of this engine."""
    from ..assets import service_for_app
    from ..dashboard_definitions import DashboardDefinitions
    return DashboardDefinitions(service_for_app(app), host.definition_scope, lambda snapshot, scope: validate_dashboard(snapshot, scope, engine))


def with_problem(data, engine):
    """A saved draft, and why it cannot be published yet if it cannot. A draft may be unfinished, so it is saved all the same."""
    from ..assets import ProjectAssetError
    try:
        validate_dashboard(data['snapshot'], data['scope']['kind'], engine)
    except ProjectAssetError as error:
        return {**data, 'problem': str(error)}
    return {**data, 'problem': ''}


def _title(engine, scope, draft):
    if engine not in ('firebird', 'postgresql') or scope == 'engine':
        return None
    return f'{ENGINES[engine]} dashboard draft' if draft else f'{ENGINES[engine]} {scope} dashboard'


def _answer(app, host, engine, owner, sid, target, observed):
    """The dashboard for what was measured: the published layout if there is one, else the standard one."""
    scope = 'engine' if sid is None else 'server' if target is None else 'database'
    if request.args.get('draft') == '1':               # the editor starts from the standard dashboard and never sees or saves a measured value
        host.definition_scope(owner, sid, target)
        return {'dashboard': dashboard_draft(engine, scope, observed, _title(engine, scope, True))}
    published = definitions(app, host, engine).published(owner, sid, target)
    shown = (bind(published['snapshot'], scope, engine, observed) if published['state'] == 'published' else
             standard(engine, scope, observed, _title(engine, scope, False)))
    data = {'observation': observed, 'dashboard': {**shown, 'version': published['version']}}
    if engine == 'postgresql' and 'family' in request.args:
        data['native'] = native_statistics(observed, scope, request.args['family'], request.args.get('page', 0, type=int))
    return data


def add_dashboard_route(api, app, host, engine):
    @api.route(f'/cdeadmin/api/monitoring/{engine}/dashboard', methods=['GET'])
    @pga_login_required
    def dashboard():
        from ..assets import ProjectAssetError, ProjectAssetForbidden
        from ..monitoring_host import MonitoringHostUnavailable

        def refuse(message, status):
            response = jsonify(success=0, errormsg=message)
            response.headers['Cache-Control'] = 'no-store'
            return response, status

        owner = current_user.id
        try:
            sid, target = _arguments()
            observed = plain(app, host.fleet(owner) if sid is None else host.snapshot(owner, sid, target))
        except PermissionError:
            return refuse(gettext('Monitoring scope is not authorized'), 403)
        except (ValueError, TypeError):
            return refuse(gettext('Invalid monitoring target'), 400)
        except MonitoringHostUnavailable:
            return refuse(gettext('Monitoring host is unavailable'), 503)
        except Exception:                              # a diagnosis of the server or of a credential is not sent
            return refuse(gettext('Monitoring request failed'), 503)
        try:
            response = jsonify(success=1, data=_answer(app, host, engine, owner, sid, target, observed))
            response.headers['Cache-Control'] = 'no-store'
            return response
        except (PermissionError, ProjectAssetForbidden):
            return refuse(gettext('Dashboard scope is not authorized'), 403)
        except (ProjectAssetError, ValueError, TypeError):
            return refuse(gettext('The dashboard layout is invalid'), 400)
        except Exception:
            app.logger.exception('The %s dashboard could not be made', engine)
            return refuse(gettext('The dashboard is unavailable'), 503)
