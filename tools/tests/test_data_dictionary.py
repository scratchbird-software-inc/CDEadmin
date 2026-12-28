"""The data dictionary of a model (docs/DESIGN_PLANNING.md DP-DOC-01, 02, 06): generated from the model, descriptions held in the model, differences with a
catalogue snapshot, native-comment plans per engine, the review queue, and the real DuckDB check of the comment statements. Real embedded Firebird design store."""

from __future__ import annotations

from flask import Flask
import pytest

from pgadmin.cdeadmin.design_store import DesignStore, StoreDDNProcess, init_routes_app
from pgadmin.cdeadmin.design_store import data_dictionary as dd
from pgadmin.cdeadmin.design_store.erd_extensions import import_erd_external
from pgadmin.cdeadmin.operations import OperationBus

SQL = """
CREATE TABLE customers (customer_id BIGINT PRIMARY KEY, email VARCHAR(255) NOT NULL, status VARCHAR(32));
CREATE TABLE orders (order_id BIGINT PRIMARY KEY, customer_id BIGINT NOT NULL REFERENCES customers (customer_id), total_cents BIGINT NOT NULL);
"""


@pytest.fixture
def model(tmp_path):
    try:
        store = DesignStore(db_path=tmp_path / 'designs.fdb')
    except Exception as error:  # noqa: BLE001
        pytest.skip('no embedded Firebird: %s' % type(error).__name__)
    proc = StoreDDNProcess(store)
    made = import_erd_external(store, proc, project_id='p1', actor_id=1, payload={'format': 'sql', 'title': 'Shop', 'sql': SQL})
    return store, proc, made['design']['id']


def by_name(rows, table, column=None):
    return next(r for r in rows if r['level'] == 'physical' and r['table'] == table and r['name'] == (column or table))


def test_the_dictionary_is_generated_from_the_model_with_types_keys_and_references(model):
    store, _proc, design_id = model
    answer = dd.read_dictionary(store, design_id=design_id)
    rows = answer['rows']
    assert answer['counts']['tables'] >= 2 and answer['counts']['described'] == 0 and answer['counts']['undescribed'] == len(rows)
    email = by_name(rows, 'customers', 'email')
    assert email['kind'] == 'column' and email['datatype'].upper().startswith('VARCHAR') and email['nullable'] is False
    assert by_name(rows, 'customers', 'customer_id')['pk'] is True
    assert by_name(rows, 'orders', 'customer_id')['references'].lower().startswith('customers')
    assert rows[0]['kind'] == 'table' and all(r['table_id'] for r in rows)                      # each table comes before its columns


def test_descriptions_owners_and_sensitivity_are_held_in_the_model_and_every_save_is_a_version(model):
    store, proc, design_id = model
    rows = dd.read_dictionary(store, design_id=design_id)['rows']
    email, table = by_name(rows, 'customers', 'email'), by_name(rows, 'customers')
    saved = dd.save_entries(store, proc, design_id=design_id, actor_id=7, entries={
        email['element_id']: {'description': 'The address mail is sent to.', 'owner': 'Customer service', 'sensitivity': 'personal'},
        table['element_id']: {'description': 'People who buy.'}})
    assert saved['saved'] == 2
    again = dd.read_dictionary(store, design_id=design_id)
    assert by_name(again['rows'], 'customers', 'email')['sensitivity'] == 'personal' and again['counts'] == {**again['counts'], 'described': 2, 'owned': 1, 'labelled': 1}
    assert again['version'] > dd.read_dictionary(store, design_id=design_id, version=1)['version'] - 1 and again['head_version'] == again['version']
    first = dd.read_dictionary(store, design_id=design_id, version=1)
    assert first['counts']['described'] == 0                                                    # the earlier save point is unchanged
    dd.save_entries(store, proc, design_id=design_id, actor_id=8, entries={email['element_id']: {'description': 'Where mail goes.', 'owner': 'Customer service', 'sensitivity': 'personal'}})
    found = dd.history(store, design_id=design_id, element_id=email['element_id'])['changes']
    assert [(c['actor_id'], c['after']['description']) for c in found] == [(8, 'Where mail goes.'), (7, 'The address mail is sent to.')]
    assert found[1]['before']['description'] == '' and found[0]['before']['description'] == 'The address mail is sent to.'
    dd.save_entries(store, proc, design_id=design_id, actor_id=7, entries={email['element_id']: {}})
    assert by_name(dd.read_dictionary(store, design_id=design_id)['rows'], 'customers', 'email')['description'] == ''      # an empty entry removes it


def test_bad_entries_and_stale_elements_are_refused_with_a_reason(model):
    store, proc, design_id = model
    email = by_name(dd.read_dictionary(store, design_id=design_id)['rows'], 'customers', 'email')['element_id']
    for entry, words in (({'description': 'x' * 2001}, 'at most 2000'), ({'owner': 'a\nb'}, 'one line'), ({'sensitivity': 'secret'}, 'must be one of'),
                         ({'description': 'a\x00b'}, 'null character'), ({'colour': 'red'}, 'description, an owner')):
        with pytest.raises(dd.DictionaryError, match=words):
            dd.save_entries(store, proc, design_id=design_id, actor_id=1, entries={email: entry})
    with pytest.raises(dd.DictionaryError, match='not in this model'):
        dd.save_entries(store, proc, design_id=design_id, actor_id=1, entries={'no-such-element': {'description': 'x'}})
    with pytest.raises(dd.DictionaryError, match='at least one'):
        dd.save_entries(store, proc, design_id=design_id, actor_id=1, entries={})


def test_a_snapshot_is_compared_and_a_description_that_differs_is_shown_on_both_sides_never_overwritten(model):
    store, proc, design_id = model
    rows = dd.read_dictionary(store, design_id=design_id)['rows']
    dd.save_entries(store, proc, design_id=design_id, actor_id=1, entries={by_name(rows, 'customers', 'email')['element_id']: {'description': 'The mail address.'},
                                                                          by_name(rows, 'customers')['element_id']: {'description': 'People who buy.'}})
    rows = dd.read_dictionary(store, design_id=design_id)['rows']
    live = [{'name': 'customers', 'comment': 'Customers', 'columns': [
        {'name': 'customer_id', 'datatype': 'BIGINT', 'nullable': False}, {'name': 'email', 'datatype': 'TEXT', 'nullable': True, 'comment': 'Mail'}, {'name': 'extra', 'datatype': 'INT'}]},
        {'name': 'audit_log', 'columns': []}]
    out = dd.compare(rows, live)
    kinds = {(d['kind'], d['table'], d['column']) for d in out['differences']}
    assert out['snapshot_has_comments'] is True
    assert ('missing_in_database', 'orders', '') in kinds and ('missing_in_model', 'audit_log', '') in kinds and ('missing_in_model', 'customers', 'extra') in kinds
    assert ('missing_in_database', 'customers', 'status') in kinds and ('type_differs', 'customers', 'email') in kinds and ('nullability_differs', 'customers', 'email') in kinds
    both = next(d for d in out['differences'] if d['kind'] == 'description_differs' and d['column'] == 'email')
    assert (both['model'], both['database']) == ('The mail address.', 'Mail')
    quiet = dd.compare(rows, [{'name': 'customers', 'columns': [{'name': 'email', 'datatype': 'VARCHAR(255)'}]}])
    assert quiet['snapshot_has_comments'] is False and 'not compared' in quiet['note'] and not any(d['kind'] == 'description_differs' for d in quiet['differences'])


def described(model_, texts):
    store, proc, design_id = model_
    rows = dd.read_dictionary(store, design_id=design_id)['rows']
    dd.save_entries(store, proc, design_id=design_id, actor_id=1, entries={by_name(rows, t, c)['element_id']: {'description': d} for (t, c), d in texts.items()})
    return dd.read_dictionary(store, design_id=design_id)['rows']


def test_comment_plans_are_per_engine_and_say_what_an_engine_cannot_take(model):
    rows = described(model, {('customers', None): "Buyers' table", ('customers', 'email'): 'Path C:\\mail'})
    pg = dd.comment_plan(rows, 'postgresql')
    assert [s['statement'] for s in pg['statements']] == ['COMMENT ON TABLE "customers" IS \'Buyers\'\' table\';', 'COMMENT ON COLUMN "customers"."email" IS \'Path C:\\mail\';']
    assert pg['executed'] is False and pg['refused'] == []
    my = dd.comment_plan(rows, 'mysql')
    assert my['statements'][0]['statement'] == "ALTER TABLE `customers` COMMENT = 'Buyers'' table';" and len(my['statements']) == 1
    assert my['refused'][0]['column'] == 'email' and 'whole definition' in my['refused'][0]['reason']
    assert dd.comment_plan(rows, 'mariadb')['refused'][0]['reason'].startswith('a MariaDB column comment')
    lite = dd.comment_plan(rows, 'sqlite')
    assert lite['statements'] == [] and {r['reason'] for r in lite['refused']} == {'SQLite has no comments on tables', 'SQLite has no comments on columns'}
    tabled = dd.comment_plan(described(model, {('customers', None): 'C:\\dir'}), 'mysql')                    # a backslash is doubled where it is an escape
    assert tabled['statements'][0]['statement'] == "ALTER TABLE `customers` COMMENT = 'C:\\\\dir';"
    with pytest.raises(dd.DictionaryError, match='not one of them'):
        dd.comment_plan(rows, 'oracle')


def test_a_plan_leaves_out_what_the_database_already_says_and_what_is_not_there(model):
    rows = described(model, {('customers', None): 'People who buy.', ('customers', 'email'): 'The mail address.', ('orders', None): 'Sales.'})
    live = [{'name': 'customers', 'comment': 'People who buy.', 'columns': [{'name': 'email', 'comment': 'old', 'datatype': 'TEXT'}]}]
    plan = dd.comment_plan(rows, 'firebird', live)
    assert [s['statement'] for s in plan['statements']] == ['COMMENT ON COLUMN "customers"."email" IS \'The mail address.\';']       # table matches; orders is not there to comment
    chosen = dd.comment_plan(rows, 'postgresql', None, only_ids=[by_name(rows, 'orders')['element_id']])
    assert [s['table'] for s in chosen['statements']] == ['orders']


def test_the_comment_statements_run_on_a_real_duckdb(model):
    duckdb = pytest.importorskip('duckdb')
    rows = described(model, {('customers', None): "Buyers' table", ('customers', 'email'): 'The mail address.'})
    plan = dd.comment_plan(rows, 'duckdb')
    con = duckdb.connect(':memory:')
    con.execute('CREATE TABLE customers (customer_id BIGINT, email VARCHAR)')
    for s in plan['statements']:
        con.execute(s['statement'].rstrip(';'))
    assert con.execute("SELECT comment FROM duckdb_tables() WHERE table_name = 'customers'").fetchone()[0] == "Buyers' table"
    assert con.execute("SELECT comment FROM duckdb_columns() WHERE table_name = 'customers' AND column_name = 'email'").fetchone()[0] == 'The mail address.'


def test_a_plan_is_queued_for_review_and_nothing_is_run(model):
    store, _proc, design_id = model
    rows = described(model, {('customers', None): 'People who buy.'})
    plan = dd.comment_plan(rows, 'postgresql')
    bus = OperationBus()
    out = dd.submit_comment_plan(plan, design_id=design_id, design_key='shop', version=3, actor_id=4, endpoint_id='env-dev', bus=bus, idempotency_key='k1')
    assert out['stage'] == 'awaiting_approval' and out['applied_immediately'] is False and out['statement_count'] == 1
    assert out['operation']['stage'] == 'awaiting_approval' and out['statement_count'] == 1
    with pytest.raises(dd.DictionaryError, match='nothing to write'):
        dd.submit_comment_plan(dd.comment_plan(rows, 'sqlite'), design_id=design_id, design_key='shop', version=3, actor_id=4, endpoint_id='e', bus=bus)


def test_the_routes_read_save_compare_plan_and_queue(tmp_path):
    app = Flask(__name__)
    app.secret_key = 'dictionary-test'
    app.config.update(TESTING=True, LOGIN_DISABLED=True, CDEADMIN_DESIGN_STORE_PATH=str(tmp_path / 'routes.fdb'))
    try:
        init_routes_app(app)
        client = app.test_client()
        made = client.post('/cdeadmin/api/projects/p1/erd/import', json={'format': 'sql', 'title': 'Shop', 'sql': SQL})
    except Exception as error:  # noqa: BLE001
        pytest.skip('no embedded Firebird: %s' % type(error).__name__)
    design_id = made.get_json()['data']['design']['id']
    url = '/cdeadmin/api/projects/p1/designs/%s/erd/dictionary' % design_id
    read = client.post(url, json={'action': 'read'}).get_json()['data']
    email = by_name(read['rows'], 'customers', 'email')
    saved = client.post(url, json={'action': 'save', 'entries': {email['element_id']: {'description': 'The mail address.', 'sensitivity': 'personal'}},
                                   'expected_head_version': read['head_version']})
    assert saved.status_code == 200
    stale = client.post(url, json={'action': 'save', 'entries': {email['element_id']: {'description': 'again'}}, 'expected_head_version': read['head_version']})
    assert stale.status_code == 409                                                             # the store refuses a save made from an old head
    bad = client.post(url, json={'action': 'save', 'entries': {email['element_id']: {'sensitivity': 'secret'}}})
    assert bad.status_code == 400 and 'must be one of' in bad.get_json()['errormsg']
    assert client.post(url, json={'action': 'compare', 'catalog_tables': [{'name': 'customers', 'columns': [{'name': 'email', 'datatype': 'TEXT'}]}]}).get_json()['data']['differences']
    plan = client.post(url, json={'action': 'plan', 'target_engine': 'postgresql'}).get_json()['data']
    assert plan['statements'][0]['statement'].startswith('COMMENT ON COLUMN') and plan['executed'] is False
    queued = client.post(url, json={'action': 'submit_review', 'target_engine': 'postgresql', 'endpoint_id': 'env-dev'}).get_json()['data']
    assert queued['stage'] == 'awaiting_approval' and queued['applied_immediately'] is False
    assert client.post(url, json={'action': 'nope'}).status_code == 400
    assert client.post(url, json={'action': 'history', 'element_id': email['element_id']}).get_json()['data']['changes'][0]['after']['sensitivity'] == 'personal'
