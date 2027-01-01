##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Monitoring dashboards, made on the host: the browser is sent a ready dashboard and only shows it."""

from .. import ddn_source as ddn
from . import embedded, firebird, mysql, postgresql
from .panels import FILE, at, bound, files, hexed, observations, page_names, panel, text, too_large, word

ENGINES = {'firebird': 'Firebird', 'postgresql': 'PostgreSQL', **mysql.LABELS, **embedded.LABELS}
FLEET_LIMIT = 128


def _fleet(snapshot, engine, limit):
    """The registered servers and their databases, ``limit`` of them; the first panel says how many were left out."""
    family = mysql if engine in mysql.LABELS else embedded
    label, remaining, panels = ENGINES[engine], limit, []
    servers = at(snapshot, 'servers') or []
    for server in servers:
        if remaining <= 0:
            break
        scopes = [(server.get('snapshot'), None, word(server, 'name'))]
        scopes += [(item.get('snapshot'), item.get('target_id'), word(item, 'name')) for item in server.get('databases') or []]
        rows, number = [], text(server['server_id'])
        for current, target, name in scopes[:remaining]:
            sample = family.sample_of(current, 'server' if target is None else 'database')
            owner = f"{engine}_fleet_{number}_{hexed('server' if target is None else target)}"
            identity = (mysql.SERVER_KEY[engine], at(sample, 'identity', mysql.SERVER_KEY[engine])) if family is mysql else ('target_id', target)
            fields = {'name': name, 'collector': at(current, 'state'), 'freshness': 'Current observation' if sample else 'Unavailable or stale',
                      'heartbeat': at(current, 'heartbeat', 'status'), identity[0]: identity[1], 'observed_at': at(sample, 'ended_at')}
            rows += [bound(f'{owner}_{hexed(key)}', f'{name}: {key}', value) for key, value in fields.items()]
        remaining -= len(scopes[:remaining])
        panels.append(panel(f'endpoint_{number}', word(server, 'name'), rows))
    shown, total = limit - remaining, sum(1 + len(server.get('databases') or []) for server in servers)
    title, basis, omitted = ((f'Owner-registered {label} inventory', 'Registrations; aliases are not deduplicated and counters are not summed',
                              'Omitted scopes; open separately from scope selector') if family is mysql else
                             (f'Owner-registered {label} files', 'File registrations; aliases are not deduplicated', 'Omitted scopes'))
    return [panel('inventory', title, [
        ('Registered endpoints', at(snapshot, 'registered_endpoints')), ('History', 'Volatile process window'), ('Identity basis', basis),
        ('Displayed scopes', shown), (omitted, total - shown)]), *panels]


def _panels(engine, scope, data, limit):
    if engine == 'firebird':
        return firebird.fleet(data) if scope == 'engine' else firebird.dashboard(data, scope)
    if engine == 'postgresql':
        return postgresql.fleet(data) if scope == 'engine' else postgresql.dashboard(data, scope)
    if scope == 'engine':
        return _fleet(data, engine, limit)
    return (mysql if engine in mysql.LABELS else embedded).dashboard(data, scope, engine)


def _title(engine, scope):
    label = ENGINES[engine]
    return f'{label} engine dashboard' if scope == 'engine' else f'{label} dashboard' if engine in ('firebird', 'postgresql') else f'{label} {scope} dashboard'


def _ready(panels, title, module):
    return {'format': ddn.FORMAT, 'entry': FILE, 'view': 'dashboard', 'files': files(panels, title, module), 'pages': page_names(panels)}


def _made(engine, scope, data, title=None):
    """The panels of the standard dashboard and the dashboard itself. A very large inventory shows fewer servers."""
    limit = FLEET_LIMIT
    while True:
        panels = _panels(engine, scope, data, limit)
        ready = _ready(panels, title or _title(engine, scope), f'scratchrobin.{engine}.monitoring')
        if scope != 'engine' or engine in ('firebird', 'postgresql') or limit == 1 or not too_large(ready['files']):
            return panels, ready
        limit //= 2


def standard(engine, scope, data, title=None):
    """Studio's own dashboard for what was measured, as a workspace with its pages."""
    return _made(engine, scope, data, title)[1]


def measured(engine, scope, data):
    """The values of the standard dashboard by row name: value, unit, rate."""
    return {row[0]: row[3:] for row in observations(_made(engine, scope, data)[0])}


def native_statistics(data, scope, family='', page=0):
    """One page of a PostgreSQL statistics family (the first one if this one was not collected), and what there is to choose from."""
    found = at(postgresql.native_statistics(data, scope), 'sources') or {}
    family = family if family in found else next(iter(found), '')
    pages = postgresql.native_pages(found.get(family))
    page = page if 0 <= page < pages else 0
    made = _ready(postgresql.native(data, scope, family, page), 'Native PostgreSQL statistics', postgresql.NATIVE)
    return {**made, 'families': list(found), 'family': family, 'family_page': page, 'family_pages': pages}
