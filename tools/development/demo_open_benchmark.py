#!/usr/bin/env python3
"""Time how long the demonstration application takes to open each engine's first database.

It signs in to the running demo (``demo.sh up``) over HTTP and repeats the requests the tree makes: engine, endpoint
verification, server, database, then the dashboard snapshot. Run it right after ``demo.sh restart`` for cold-server
numbers (the server keeps each catalog listing until it is refreshed, so the second pass is warm), and compare two
commits by running it on each.

    python tools/development/demo_open_benchmark.py                  # the five engines with a demo server
    python tools/development/demo_open_benchmark.py firebird mysql   # chosen engines
    python tools/development/demo_open_benchmark.py --snapshot       # also time the dashboard snapshot

The credentials are the demonstration ones in tools/reference_engine_demos/README.md; nothing here touches a real
configuration. PostgreSQL is browsed through the inherited tree and is not covered.
"""
import argparse
import re
import sys
import time
from urllib.parse import urlencode

import requests

BASE = 'http://127.0.0.1:5051'
ENGINES = ('sqlite', 'duckdb', 'firebird', 'mysql', 'mariadb')
DEMO_USER = 'Dalton@local.invalid'
DEMO_SECRET = 'CDEadminDemo-2026!'


def login(base=BASE):
    session = requests.Session()
    page = session.get(base + '/?key=cdeadmin-demo')
    token = re.search(r'"csrfToken": "([^"]+)"', page.text).group(1)
    reply = session.post(base + '/authenticate/login', allow_redirects=False, data={
        'csrf_token': token, 'email': DEMO_USER, 'password': DEMO_SECRET,
        'database_key': DEMO_SECRET, 'next': '/browser/'})
    if reply.status_code not in (200, 302):
        raise SystemExit(f'Sign-in refused ({reply.status_code}); is the demo running (demo.sh up)?')
    script = session.get(base + '/browser/js/utils.js').text
    session.headers['X-CDE-CSRFToken'] = re.search(
        r'[\'"]([A-Za-z0-9_\-]{20,}\.[A-Za-z0-9_\-]+\.[A-Za-z0-9_\-]+)[\'"]', script).group(1)
    return session


def timed(call, *args, **options):
    started = time.perf_counter()
    reply = call(*args, **options)
    return reply, time.perf_counter() - started


def open_first_database(session, engine, base=BASE, snapshot=False):
    steps = []
    reply, seconds = timed(session.get, f'{base}/browser/engine_type/children/1/{engine}')
    steps.append(('engine', seconds, reply.status_code))
    server_id = reply.json()['data'][0]['_id']
    reply, seconds = timed(session.post, f'{base}/browser/server/verify_endpoint/1/{server_id}', json={})
    steps.append(('verify', seconds, reply.status_code))
    reply, seconds = timed(session.get, f'{base}/browser/server/children/1/{server_id}')
    steps.append(('server', seconds, reply.status_code))
    database = next(node for node in reply.json()['data'] if node.get('children_url'))
    reply, seconds = timed(session.get, base + database['children_url'])
    steps.append(('database', seconds, reply.status_code))
    if snapshot:
        query = urlencode({
            'node_type': database.get('_type', ''), 'object_kind': 'database', 'server_id': server_id,
            'database_target_id': database.get('cde_database_target_id') or database.get('_id', ''),
            'resource_id': database.get('cde_resource_id', ''), 'schema': '',
            'object_name': database.get('label', ''),
            'database_name': database.get('cde_database') or database.get('label', ''),
            'engine_id': database.get('cde_engine_id', ''), 'window': '1h', 'record_sample': '0'})
        reply, seconds = timed(session.get, f'{base}/cdeadmin/api/object_dashboard/snapshot?{query}')
        steps.append(('snapshot', seconds, reply.status_code))
    return steps


def main(arguments=None):
    parser = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    parser.add_argument('engines', nargs='*', default=list(ENGINES))
    parser.add_argument('--snapshot', action='store_true', help='also time the dashboard snapshot')
    parser.add_argument('--base', default=BASE)
    options = parser.parse_args(arguments)
    session = login(options.base)
    failed = False
    for engine in options.engines:
        for attempt in ('cold', 'warm'):
            steps = open_first_database(session, engine, options.base, options.snapshot)
            failed = failed or any(code != 200 for _, _, code in steps)
            print(f'{engine:9s} {attempt}: ' + '  '.join(f'{name} {seconds:5.2f}s/{code}' for name, seconds, code in steps))
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main())
