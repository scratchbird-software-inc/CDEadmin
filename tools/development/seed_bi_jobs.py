"""Seed a review set of BI jobs into the development demonstration (docs/ANALYTICS_JOB_MODEL.md).

Run by ``demo.sh seed-bi`` inside the demo launcher (the application's settings are already applied, the application is stopped).
It gives the reviewer every part of the BI interface something to show:

* a richer set of tables in the demonstration SQLite file (``bi_sales``, ``bi_products``; generated, untracked, recreated when missing);
* jobs at every status (WIP, DRAFT, PENDING, APPROVED), an approved job that was replaced by a new revision (so one shows as DEPRECATED),
  all attached to the ``analytics`` project;
* two connections (SQLite and DuckDB), cached datasources with interval, schedule, manual and Kafka triggers, a cross-connection join,
  and a local editable table with rows;
* displays of every chart type with the display options (sort, top N, number format, colour, conditional formatting, axis titles, scale,
  goal, several series, legend) and dashboards with filters and each click mode;
* Git history switched on for the demo, over a repository folder and a bare remote under the demo state directory (a local path: nothing
  here reaches any network).

Idempotent: a job whose name already exists is left alone.  Nothing here touches a real configuration: the demo state directory only.
PostgreSQL Licence.
"""
import json
import random
import sqlite3
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DEMO_DATA = ROOT / 'tools/reference_engine_demos/data'
DEMO_SQLITE = DEMO_DATA / 'cdeadmin_demo.sqlite'
STATE = ROOT / '.devstate/demo'
PROJECT = 'analytics'
SQLITE_SERVER, DUCKDB_SERVER = 'Local SQLite Demo', 'Local DuckDB Demo'

REGIONS = ['North', 'South', 'East', 'West']
CHANNELS = ['Online', 'Retail', 'Partner']
STATUSES = ['paid', 'paid', 'paid', 'shipped', 'open', 'cancelled']
PRODUCTS = [('Pump A', 'Pumps', 420), ('Pump B', 'Pumps', 780), ('Valve X', 'Valves', 95), ('Valve Y', 'Valves', 140),
            ('Sensor S1', 'Sensors', 60), ('Sensor S2', 'Sensors', 115), ('Controller C', 'Controllers', 1250)]
REPS = ['Ada Lovelace', 'Grace Hopper', 'Katherine Johnson', 'Mary Jackson']


def make_tables():
    """Create the review tables in the demonstration SQLite file when they are missing (deterministic content)."""
    connection = sqlite3.connect(DEMO_SQLITE)
    try:
        connection.execute('CREATE TABLE IF NOT EXISTS bi_products (product VARCHAR(40) PRIMARY KEY, category VARCHAR(40), list_price INTEGER)')
        connection.execute('CREATE TABLE IF NOT EXISTS bi_sales (order_id INTEGER PRIMARY KEY, order_date VARCHAR(10), order_month VARCHAR(7), '
                           'region VARCHAR(20), channel VARCHAR(20), product VARCHAR(40), category VARCHAR(40), customer_id INTEGER, '
                           'status VARCHAR(20), quantity INTEGER, unit_price INTEGER, amount INTEGER, sales_rep VARCHAR(60))')
        if not connection.execute('SELECT COUNT(*) FROM bi_products').fetchone()[0]:
            connection.executemany('INSERT INTO bi_products VALUES (?, ?, ?)', PRODUCTS)
        if not connection.execute('SELECT COUNT(*) FROM bi_sales').fetchone()[0]:
            rng = random.Random(2026)
            rows = []
            for order_id in range(1, 301):
                month = rng.randint(1, 12)
                day = rng.randint(1, 28)
                product, category, price = rng.choice(PRODUCTS)
                quantity = rng.randint(1, 12)
                rows.append((order_id, f'2026-{month:02d}-{day:02d}', f'2026-{month:02d}', rng.choice(REGIONS), rng.choice(CHANNELS), product,
                             category, rng.randint(1, 3), rng.choice(STATUSES), quantity, price, quantity * price, rng.choice(REPS)))
            connection.executemany('INSERT INTO bi_sales VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)', rows)
        connection.commit()
    finally:
        connection.close()


def git(*arguments, cwd):
    subprocess.run(['git', *arguments], cwd=cwd, check=True, capture_output=True, text=True,
                   env={'PATH': '/usr/bin:/bin:/usr/local/bin', 'HOME': str(STATE), 'GIT_CONFIG_GLOBAL': '/dev/null', 'GIT_CONFIG_SYSTEM': '/dev/null'})


def make_git_folders():
    """A repository folder and a bare remote under the demo state directory (a local path: nothing reaches a network)."""
    base = STATE / 'bi-git'
    repo, remote = base / 'repo', base / 'remote.git'
    base.mkdir(parents=True, exist_ok=True)
    if not (remote / 'HEAD').exists():
        remote.mkdir(parents=True, exist_ok=True)
        git('init', '--bare', '-b', 'main', cwd=remote)
    if not (repo / '.git').exists():
        repo.mkdir(parents=True, exist_ok=True)
        git('init', '-b', 'main', cwd=repo)
    return str(repo), str(remote)


# ---- the jobs -------------------------------------------------------------------------------------------------------------
def trigger_interval(seconds=900):
    return {'kind': 'interval', 'seconds': seconds}


def display(name, chart, source, **more):
    return {'name': name, 'chart_type': chart, 'datasources': [source], **more}


def agg(group_by, function='count', value=None, series_by=None):
    return {'group_by': group_by, **({'series_by': series_by} if series_by else {}), 'function': function, **({'value': value} if value else {})}


def main(user_email):
    sys.path.insert(0, str(ROOT / 'web'))
    import builtins
    builtins.SERVER_MODE = False
    from flask_login import login_user
    from pgadmin import create_app
    from pgadmin.cdeadmin.bi_jobs import statuses as st
    from pgadmin.cdeadmin.bi_jobs.cache_engine import CacheEngine
    from pgadmin.cdeadmin.bi_jobs.errors import BIJobError
    from pgadmin.cdeadmin.bi_jobs.routes import local_store_path, store_for_app
    from pgadmin.cdeadmin.bi_jobs.service import BIJobService
    from pgadmin.cdeadmin.endpoints.service import EndpointService
    from pgadmin.cdeadmin.workspace.service import service_for_app
    from pgadmin.model import Server, User, db

    if not DEMO_SQLITE.is_file():
        print(json.dumps({'error': f'{DEMO_SQLITE} is missing; run demo.sh engines start first'}))
        return 1
    import os
    rebuild = bool(os.environ.get('CDEADMIN_BI_REBUILD'))
    make_tables()
    repo, remote = make_git_folders()
    app = create_app()
    made, skipped, problems = [], [], []
    with app.test_request_context('/'):
        user = User.query.filter_by(email=user_email).first()
        login_user(user)
        uid = user.id
        store = store_for_app(app)
        service = BIJobService(db.session, purge_cache=lambda job_id, ds: CacheEngine(store).purge(job_id, ds) if ds.get('mode') in ('cached', 'local') else None,
                               git_root=str(Path(local_store_path(app)).parent / 'git'))
        workspace = service_for_app(app)
        servers = {name: Server.query.filter_by(user_id=uid, name=name).first() for name in (SQLITE_SERVER, DUCKDB_SERVER)}
        if servers[SQLITE_SERVER] is None:
            print(json.dumps({'error': f'the {SQLITE_SERVER!r} profile is not registered'}))
            return 1

        def connection_of(server, engine, database):
            target = None
            try:
                found = EndpointService._managed_endpoint(server)[0].database_targets
                target = str(found[0].id) if found else None
            except Exception:                                   # a profile without database targets: the connection works without one
                target = None
            return {'connection_ref': f'{server.id}:main', 'server_id': server.id, 'database_target_id': target, 'label': server.name,
                    'engine': engine, 'account_name': '', 'database_name': database}

        known_columns = {}

        def columns_of(server, table):
            if (server.id, table) not in known_columns:        # read once: see the DuckDB note in the problems list
                found = workspace.bi_action(server, 'bi_job_columns', {'name': table})['columns']
                known_columns[(server.id, table)] = [{'name': c['name'], 'type': c.get('type') or '', 'primary_key': bool(c.get('primary_key'))} for c in found]
            return known_columns[(server.id, table)]

        def cached(server, table, name=None, triggers=None, **more):
            conn = f'{server.id}:main'
            return {'name': name or table, 'mode': 'cached', 'connection_ref': conn, 'object': {'kind': 'table', 'name': table},
                    'columns': columns_of(server, table), 'cache': {'refresh': {'triggers': triggers or [trigger_interval()]}}, **more}

        def refresh(job, names=None):
            for ds in job['datasources']:
                if ds['mode'] != 'cached' or (names and ds['name'] not in names):
                    continue
                server = next((s for s in servers.values() if s is not None and f'{s.id}:main' == ds.get('connection_ref')), None)
                if server is None:
                    continue
                try:
                    workspace.bi_action(server, 'bi_job_refresh', {'datasource': ds, 'job_id': job['job_id'], 'trigger': 'manual'})
                except Exception as error:                      # an engine that is not running leaves the cache empty and visible as such
                    problems.append(f'{job["name"]}: refresh of {ds["name"]} failed: {str(error)[:120]}')

        def step(label, call):
            try:
                return call()
            except BIJobError as error:
                problems.append(f'{label}: {error}')
            except Exception as error:                          # noqa: BLE001 - report and carry on with the rest of the seed
                problems.append(f'{label}: {type(error).__name__}: {str(error)[:160]}')
            return None

        from pgadmin.cdeadmin.endpoints.service import service_for_app as endpoint_service_for_app
        for name, server in servers.items():                    # a workspace opens only on a verified endpoint (file engines need no credentials)
            if server is not None:
                step(f'verify {name}', lambda server=server: endpoint_service_for_app(app).verify_server(server, None, connect_as=None, database_target_id=None))
        db.session.commit()

        def start(name, description, connections):
            for found in [j for j in service.list(uid) if j['name'] == name]:
                if service.get(uid, found['job_id'])['displays'] and not rebuild:
                    skipped.append(name)
                    return None
                if found['status'] == st.APPROVED:               # an approved job cannot be deleted: it stays as it is
                    skipped.append(name)
                    return None
                service.delete(uid, found['job_id'])           # a job left half built by an interrupted seed, or asked for with --rebuild
            job = service.create(uid, name=name, description=description)
            service.set_connections(uid, job['job_id'], connections)
            step(f'{name}: project', lambda: service.attach_project(uid, job['job_id'], PROJECT))
            made.append(name)
            return job['job_id']

        def add(job_id, label, call, *args):
            return step(f'{label}', lambda: call(uid, job_id, *args))

        def move(job_id, *targets):
            for target in targets:
                step(f'status {target}', lambda: service.move_status(uid, job_id, target, comment='Seeded for review' if target == st.APPROVED else ''))

        # Git history for the demo: a repository folder and a remote under the demo state directory; commits on status changes.
        step('git settings', lambda: service.set_git_settings('application', '', {'enabled': True, 'repository': repo, 'remote': remote, 'branch': 'main',
                                                                                  'directory': 'jobs', 'commit_on_status': True}))
        sqlite, duck = servers[SQLITE_SERVER], servers[DUCKDB_SERVER]
        c_sqlite = connection_of(sqlite, 'SQLite', 'cdeadmin_demo.sqlite')
        c_duck = connection_of(duck, 'DuckDB', 'cdeadmin_demo.duckdb') if duck is not None else None
        if c_duck and step('DuckDB columns', lambda: columns_of(duck, 'service.customers')) is None:
            problems.append('BI jobs cannot read DuckDB results yet (they are columnar), so the second connection and a join across two connections were left '
                            'out; the join below joins two SQLite tables instead')
            c_duck = None

        # ---- 1. Sales analysis (WIP): everything --------------------------------------------------------------------------
        job_id = start('Sales analysis', 'The main review job: every display type and option, a join across two connections, a local table.',
                       [c for c in (c_sqlite, c_duck) if c])
        if job_id:
            sources = [cached(sqlite, 'bi_sales', 'sales', [trigger_interval(900), {'kind': 'schedule', 'cron': '0 6 * * *', 'time_zone': 'UTC'}, {'kind': 'manual'}]),
                       cached(sqlite, 'bi_products', 'products'),
                       cached(sqlite, 'bi_sales', 'sales_feed', [trigger_interval(3600), {'kind': 'kafka', 'topic': 'sales.events'}])]
            if c_duck:
                sources.append(cached(duck, 'service.customers', 'customers'))
            sources.append({'name': 'region_targets', 'mode': 'local', 'writable': True,
                            'columns': [{'name': 'region', 'type': 'varchar(20)', 'primary_key': True}, {'name': 'target', 'type': 'integer'}]})
            for ds in sources:
                add(job_id, f'datasource {ds["name"]}', service.set_datasource, ds)
            job = service.get(uid, job_id)
            refresh(job)
            for region, target in zip(REGIONS, (60000, 45000, 52000, 38000)):
                step(f'target {region}', lambda: CacheEngine(store).write(job_id, next(d for d in service.get(uid, job_id)['datasources'] if d['name'] == 'region_targets'),
                                                                           'insert', {'region': region, 'target': target}, user=user_email))
            if not c_duck:
                sources_fallback = cached(sqlite, 'customers', 'customers')
                add(job_id, 'datasource customers', service.set_datasource, sources_fallback)
                refresh(service.get(uid, job_id), ['customers'])
            if True:
                add(job_id, 'join', service.set_datasource, {'name': 'sales_with_customers', 'mode': 'joined', 'derived': {
                    'kind': 'join', 'base': 'sales', 'joins': [{'source': 'customers', 'type': 'left', 'cardinality': 'many_to_one',
                                                                 'on': [{'left': {'source': 'sales', 'column': 'customer_id'}, 'right': {'source': 'customers', 'column': 'customer_id'}}]}],
                    'select': [{'source': 'customers', 'column': 'name'}, {'source': 'customers', 'column': 'city'},
                               {'source': 'sales', 'column': 'amount'}, {'source': 'sales', 'column': 'status'}]}})
            money = {'number_format': {'prefix': '$', 'decimals': 0}}
            displays = [
                display('Revenue by region', 'bar', 'sales', aggregate=agg('region', 'sum', 'amount'), click='cross_filter',
                        options={'sort': 'value_desc', **money, 'x_title': 'Region', 'y_title': 'Revenue', 'goal': {'value': 40000, 'label': 'Target per region'}}),
                display('Revenue by region and channel', 'bar', 'sales', aggregate=agg('region', 'sum', 'amount', 'channel'), click='highlight',
                        options={'stack': 'stacked', **money, 'x_title': 'Region'}),
                display('Orders by region and channel side by side', 'bar', 'sales', aggregate=agg('region', 'count', None, 'channel'),
                        options={'stack': 'grouped', 'legend': False}),
                display('Channel mix 100 percent', 'bar', 'sales', aggregate=agg('region', 'count', None, 'channel'), options={'stack': 'percent'}),
                display('Revenue by month', 'line', 'sales', aggregate=agg('order_month', 'sum', 'amount'), options={'y_min': 0, 'y_max': 120000, **money, 'y_title': 'Revenue'}),
                display('Revenue by month and category', 'area', 'sales', aggregate=agg('order_month', 'sum', 'amount', 'category'), click='none'),
                display('Revenue by category', 'pie', 'sales', aggregate=agg('category', 'sum', 'amount'), options={'sort': 'value_desc', 'top_n': 4}),
                display('Total revenue', 'kpi', 'sales', aggregate={'function': 'sum', 'value': 'amount'}, options={'number_format': {'prefix': '$', 'compact': True}}),
                display('Average order value', 'metric', 'sales', aggregate={'function': 'avg', 'value': 'amount'}, options={'number_format': {'prefix': '$', 'decimals': 2}}),
                display('Orders', 'table', 'sales', options={'conditional_formatting': [
                    {'column': 'amount', 'operator': '>', 'value': 5000, 'color': '#fde68a'},
                    {'column': 'status', 'operator': '=', 'value': 'cancelled', 'color': '#7f1d1d', 'row': True}]}),
                display('Revenue by product', 'table', 'sales', aggregate=agg('product', 'sum', 'amount'),
                        options={'sort': 'value_desc', 'conditional_formatting': [{'column': 'sum_amount', 'operator': 'between', 'value': 20000, 'value2': 60000, 'color': '#bbf7d0'}]}),
                display('Unit price against quantity', 'scatter', 'sales', mapping={'x': 'quantity', 'y': 'unit_price'}),
                display('Orders by status', 'funnel', 'sales', aggregate=agg('status', 'count'), options={'sort': 'value_desc'}),
                display('Targets by region', 'bar', 'region_targets', mapping={'x': 'region', 'y': 'target'}, options={'color': '#16a34a'}),
            ]
            if True:
                displays.append(display('Revenue per customer joined', 'bar', 'sales_with_customers', aggregate=agg('name', 'sum', 'amount'), options=money))
            for d in displays:
                add(job_id, f'display {d["name"]}', service.set_display, d)
            add(job_id, 'dashboard', service.set_dashboard, {'name': 'Sales overview', 'title': 'Sales overview', 'columns': 3,
                                                           'displays': ['Total revenue', 'Average order value', 'Revenue by region', 'Revenue by region and channel',
                                                                        'Revenue by month', 'Revenue by category', 'Orders', 'Orders by status'],
                                                           'filters': [{'column': 'region', 'label': 'Region'}, {'column': 'channel', 'label': 'Channel'},
                                                                       {'column': 'status', 'label': 'Status'}]})
            add(job_id, 'dashboard', service.set_dashboard, {'name': 'Trends and targets', 'columns': 2,
                                                           'displays': ['Revenue by month and category', 'Targets by region', 'Channel mix 100 percent'],
                                                           'filters': [{'column': 'region', 'label': 'Region'}]})

        # ---- 2. Field service overview (DRAFT): the small demonstration tables ------------------------------------------------
        job_id = start('Field service overview', 'Work orders, assets and customers of the demonstration estate.', [c_sqlite])
        if job_id:
            for table in ('work_orders', 'assets', 'customers'):
                add(job_id, f'datasource {table}', service.set_datasource, cached(sqlite, table))
            refresh(service.get(uid, job_id))
            for d in (display('Work orders by status', 'bar', 'work_orders', aggregate=agg('status', 'count'), options={'show_values': True}),
                      display('Priority mix', 'pie', 'work_orders', aggregate=agg('priority', 'count')),
                      display('Work orders', 'table', 'work_orders', options={'conditional_formatting': [{'column': 'priority', 'operator': '<=', 'value': 1, 'color': '#fecaca'}]}),
                      display('Assets by type', 'bar', 'assets', aggregate=agg('asset_type', 'count'), options={'x_title': 'Asset type'}),
                      display('Open work orders', 'kpi', 'work_orders', aggregate={'function': 'count'})):
                add(job_id, f'display {d["name"]}', service.set_display, d)
            add(job_id, 'dashboard', service.set_dashboard, {'name': 'Operations', 'columns': 2,
                                                           'displays': ['Open work orders', 'Work orders by status', 'Priority mix', 'Assets by type'],
                                                           'filters': [{'column': 'status', 'label': 'Status'}]})
            move(job_id, st.DRAFT)

        # ---- 3. Quarterly review (PENDING) -------------------------------------------------------------------------------------
        job_id = start('Quarterly review', 'Waiting for approval.', [c_sqlite])
        if job_id:
            add(job_id, 'datasource sales', service.set_datasource, cached(sqlite, 'bi_sales', 'sales'))
            refresh(service.get(uid, job_id))
            for d in (display('Revenue by quarter region', 'bar', 'sales', aggregate=agg('region', 'sum', 'amount'), options={'sort': 'label_asc'}),
                      display('Orders', 'kpi', 'sales', aggregate={'function': 'count'})):
                add(job_id, f'display {d["name"]}', service.set_display, d)
            move(job_id, st.DRAFT, st.PENDING)

        # ---- 4. Executive KPIs: approved, then replaced by a new revision (the first shows as DEPRECATED) ------------------------
        first = start('Executive KPIs', 'Approved, then replaced by a newer revision.', [c_sqlite])
        if first:
            add(first, 'datasource sales', service.set_datasource, cached(sqlite, 'bi_sales', 'sales'))
            refresh(service.get(uid, first))
            add(first, 'display revenue', service.set_display, display('Revenue', 'kpi', 'sales', aggregate={'function': 'sum', 'value': 'amount'}, options={'number_format': {'prefix': '$', 'compact': True}}))
            move(first, st.DRAFT, st.PENDING, st.APPROVED)
            second = step('new revision', lambda: service.new_revision(uid, first))
            if second:
                second_id = second['job_id']
                refresh(service.get(uid, second_id))
                add(second_id, 'display orders', service.set_display, display('Orders', 'kpi', 'sales', aggregate={'function': 'count'}))
                move(second_id, st.DRAFT, st.PENDING, st.APPROVED)
                step('deprecate', lambda: service.confirm_deprecation(uid, first, target_kind='replacement', replacement_job_id=second_id, reason='Replaced by revision 2'))

        if rebuild:                                             # approved jobs are not rebuilt, but their caches are refreshed
            for job in service.list(uid):
                if job['name'] == 'Executive KPIs':
                    refresh(service.get(uid, job['job_id']))

        # Send the first job's history to the demonstration remote so Pull and Push have something to compare.
        for job in service.list(uid):
            if job['name'] == 'Sales analysis':
                step('git commit', lambda: service.commit_to_git(uid, job['job_id'], trigger='manual', message='Seeded for review'))
                step('git push', lambda: service.git_push(uid, job['job_id']))
        db.session.commit()
    print(json.dumps({'created': made, 'existing': skipped, 'problems': problems}, indent=2))
    return 0


if __name__ == '__main__':
    raise SystemExit(main(sys.argv[1]))
