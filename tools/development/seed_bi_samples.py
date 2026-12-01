"""Seed sample BI questions and a dashboard into the development environment's design store.

Run by ``demo.sh`` inside the demo launcher (the application's settings are already applied), after the demonstration
profiles are registered. Each question runs against the demonstration SQLite database and keeps the real result rows
as its preview, so a chart opens with data from the demo estate rather than the placeholder series. Idempotent: a design
with the same key is left alone.

PostgreSQL Licence.
"""
import json
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DEMO_SQLITE = ROOT / 'tools/reference_engine_demos/data/cdeadmin_demo.sqlite'
PROJECT = 'analytics'
SQLITE_SERVER = 'Local SQLite Demo'


def questions(endpoint_id):
    """The sample questions: (key, title, description, chart type, query)."""
    def sb(relation, columns, measures=(), joins=(), order=None, limit=100):
        query = {'from': {'relation': ['main', relation], 'alias': relation},
                 'columns': [{'column': [relation, c], 'alias': c} for c in columns],
                 'measures': [{'function': f, 'column': [relation, c], 'alias': a} for f, c, a in measures],
                 'limit': limit}
        if joins:
            query['joins'] = list(joins)
        return query
    return [
        ('work-orders-by-status', 'Work orders by status', 'How many work orders are in each state.', 'bar',
         {'sbsql': sb('work_orders', ['status'], [('count', 'work_order_id', 'work_orders')])}),
        ('work-orders-by-priority', 'Work orders by priority', 'Share of work orders at each priority level.', 'pie',
         {'sbsql': sb('work_orders', ['priority'], [('count', 'work_order_id', 'work_orders')])}),
        ('customers-by-region', 'Customers by region', 'Customer count per sales region.', 'table',
         {'sbsql': sb('customers', ['region'], [('count', 'customer_id', 'customers')])}),
        ('assets-by-type', 'Assets by type', 'Installed assets grouped by type.', 'bar',
         {'sbsql': sb('assets', ['asset_type'], [('count', 'asset_id', 'assets')])}),
        ('total-work-orders', 'Total work orders', 'A single headline number.', 'kpi',
         {'sbsql': {'from': {'relation': ['main', 'work_orders'], 'alias': 'work_orders'}, 'columns': [],
                    'measures': [{'function': 'count', 'column': ['work_orders', 'work_order_id'],
                                  'alias': 'total'}], 'limit': 1}}),
        ('open-work-orders', 'Open work orders (SQL)', 'A hand-written read-only SELECT.', 'table',
         {'raw_sql': "SELECT w.work_order_id, w.summary, w.priority, w.technician FROM work_orders w "
                     "WHERE w.status = 'open' ORDER BY w.priority, w.work_order_id"}),
    ]


def preview(question):
    """Run the question on the demonstration SQLite file and return its rows (the design's preview)."""
    from pgadmin.cdeadmin.design_store.bi_ddn import compile_bi_question_sql
    compiled = compile_bi_question_sql(question, dialect='sqlite')
    connection = sqlite3.connect(f'file:{DEMO_SQLITE}?mode=ro', uri=True)
    try:
        return [list(row) for row in connection.execute(compiled['sql'], compiled['bound_params']).fetchall()]
    finally:
        connection.close()


def main(user_email):
    sys.path.insert(0, str(ROOT / 'web'))
    import builtins
    builtins.SERVER_MODE = False
    from flask_login import login_user
    from pgadmin import create_app
    from pgadmin.cdeadmin.design_store.bi_ddn import BIDesignSync, default_dashboard_model, default_question_model
    from pgadmin.cdeadmin.design_store.routes import process_for_app, store_for_app
    from pgadmin.cdeadmin.design_store.service import DesignStoreError
    from pgadmin.cdeadmin.endpoints.service import EndpointService
    from pgadmin.model import Server, User

    if not DEMO_SQLITE.is_file():
        print(json.dumps({'error': f'{DEMO_SQLITE} is missing; run demo.sh engines start first'}))
        return 1
    app = create_app()
    created, existing = [], []
    with app.test_request_context('/'):
        user = User.query.filter_by(email=user_email).first()
        login_user(user)
        server = Server.query.filter_by(user_id=user.id, name=SQLITE_SERVER).first()
        if server is None:
            print(json.dumps({'error': f'the {SQLITE_SERVER!r} profile is not registered'}))
            return 1
        endpoint_id = str(EndpointService._managed_endpoint(server)[0].id)
        store, sync = store_for_app(app), BIDesignSync(store_for_app(app), process_for_app(app))
        ids = {}
        for key, title, description, chart, query in questions(endpoint_id):
            try:
                found = store.get_design_by_key(PROJECT, key)
            except DesignStoreError:
                found = None
            if found:
                ids[key] = found['id']
                existing.append(key)
                continue
            model = default_question_model(title, endpoint_id=endpoint_id, visualization={'type': chart},
                                           result_policy={'description': description}, **query)
            model['preview_rows'] = preview(model)
            design = sync.create_question(project_id=PROJECT, key=key, title=title, actor_id=user.id,
                                          question=model, endpoint_id=endpoint_id,
                                          note='Sample question over the demonstration SQLite database')
            ids[key] = design['design']['id']
            created.append(key)
        key = 'service-operations-overview'
        try:
            found = store.get_design_by_key(PROJECT, key)
        except DesignStoreError:
            found = None
        if found:
            existing.append(key)
        else:
            def card(card_id, qkey, title, vis, x, y, w, h):
                return {'id': card_id, 'type': 'question', 'title': title, 'layout': {'x': x, 'y': y, 'w': w, 'h': h},
                        'question': {'question_design_id': ids[qkey], 'follow_latest_accepted': False},
                        'visualization': {'type': vis}}
            cards = [
                card('total', 'total-work-orders', 'Total work orders', 'kpi', 0, 0, 6, 6),
                card('status', 'work-orders-by-status', 'Work orders by status', 'bar', 6, 0, 9, 8),
                card('priority', 'work-orders-by-priority', 'Priority mix', 'pie', 15, 0, 9, 8),
                card('assets', 'assets-by-type', 'Assets by type', 'bar', 0, 8, 12, 8),
                card('regions', 'customers-by-region', 'Customers by region', 'table', 12, 8, 12, 8),
                {'id': 'about', 'type': 'text', 'title': 'About this dashboard', 'layout': {'x': 0, 'y': 6, 'w': 6, 'h': 2},
                 'text': {'markdown': 'Sample dashboard over the demonstration SQLite database.'}},
            ]
            for item in cards:
                if item['type'] == 'question':
                    source = next(k for k, v in ids.items() if v == item['question']['question_design_id'])
                    item['preview_rows'] = store_preview(sync, store, ids[source])
            dashboard = default_dashboard_model(name='Service operations overview', cards=cards,
                                                description='Sample dashboard built from the sample questions.')
            sync.create_dashboard(project_id=PROJECT, key=key, title='Service operations overview', actor_id=user.id,
                                  dashboard=dashboard, note='Sample dashboard')
            created.append(key)
    print(json.dumps({'created': created, 'already_present': existing}, indent=1))
    return 0


def store_preview(sync, store, design_id):
    from pgadmin.cdeadmin.design_store.bi_ddn import ddn_to_question
    return ddn_to_question(store.get_design(design_id)['version']['ddn_text'])['question'].get('preview_rows') or []


if __name__ == '__main__':
    raise SystemExit(main(sys.argv[1]))
