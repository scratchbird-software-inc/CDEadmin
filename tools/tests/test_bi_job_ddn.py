##########################################################################
# CDEadmin - Multi-engine Database Administration
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
##########################################################################
"""The job file (SBN): what it holds, what it never holds, and a lossless round trip."""
import json

import pytest

from pgadmin.cdeadmin.bi_jobs import statuses as st
from pgadmin.cdeadmin.bi_jobs.datasource import normalize_datasource
from pgadmin.cdeadmin.bi_jobs.display import normalize_dashboard, normalize_display
from pgadmin.cdeadmin.bi_jobs.errors import BIJobError
from pgadmin.cdeadmin.bi_jobs.job_ddn import export_job, plan_import, read_bundle
from pgadmin.cdeadmin.design_store.shared_ddn import inspect_ddn_text

CONN = {'connection_ref': '7:main', 'server_id': 7, 'database_target_id': 'tgt1', 'label': 'pg-prod / sales', 'engine': 'PostgreSQL',
        'account_name': 'sales_ro_SECRET', 'database_name': 'sales'}


def make_job(status='WIP'):
    orders = normalize_datasource({'name': 'orders', 'mode': 'cached', 'connection_ref': '7:main', 'object': {'kind': 'table', 'name': 'public.orders'},
                                   'columns': [{'name': 'order_id', 'type': 'integer', 'primary_key': True}, {'name': 'region', 'type': 'varchar(20)'}, {'name': 'amount', 'type': 'numeric(12,2)'}],
                                   'cache': {'refresh': {'triggers': [{'kind': 'interval', 'seconds': 900}]}},
                                   'identity': 'as_user', 'account_ref': 'svc-secret-ref', 'security': {'policies': ['eu_only']}})
    targets = normalize_datasource({'name': 'targets', 'mode': 'local', 'writable': True,
                                    'columns': [{'name': 'region', 'type': 'varchar(20)', 'primary_key': True}, {'name': 'target', 'type': 'integer'}],
                                    'write': {'actions': [{'kind': 'insert'}, {'kind': 'update'}]}})
    vs = normalize_datasource({'name': 'orders_vs_targets', 'mode': 'joined', 'columns': [{'name': 'region', 'type': 'varchar(20)'}, {'name': 'target', 'type': 'integer'}],
                               'derived': {'kind': 'join', 'base': 'orders', 'joins': [{'source': 'targets', 'type': 'left', 'cardinality': 'many_to_one', 'on': [
                                   {'left': {'source': 'orders', 'column': 'region'}, 'right': {'source': 'targets', 'column': 'region'}}]}],
                                           'select': [{'source': 'orders', 'column': 'region'}, {'source': 'targets', 'column': 'target'}]}})
    # an as_user datasource needs its project in a real job; the file must not carry it either way
    displays = [dict(normalize_display({'name': 'By region', 'chart_type': 'bar', 'datasources': ['orders'], 'aggregate': {'group_by': 'region', 'function': 'sum', 'value': 'amount'},
                                        'click': 'highlight'}, ['orders']), id='d1'),
                dict(normalize_display({'name': 'Targets', 'chart_type': 'table', 'datasources': ['orders_vs_targets']}, ['orders_vs_targets']), id='d2')]
    boards = [dict(normalize_dashboard({'name': 'Board', 'displays': ['By region', 'Targets'], 'columns': 2, 'filters': [{'column': 'region'}]}, ['By region', 'Targets']), id='b1')]
    return {'job_id': 'job-1', 'name': 'Sales overview', 'description': 'Weekly', 'tags': ['weekly'], 'language': 'en', 'status': status, 'revision': 2,
            'run_as': {'mode': 'as_user', 'account_ref': 'svc-secret-ref'}, 'connections': [CONN], 'datasources': [orders, targets, vs], 'displays': displays,
            'dashboards': boards, 'parameters': []}


def text_of(job):
    return export_job(job)[0].decode('utf-8')


def test_the_file_is_ddn_text_that_the_dialect_accepts_and_holds_the_job():
    text = text_of(make_job())
    assert text.startswith('version sbnd_v1.00')
    assert inspect_ddn_text(text)                                       # the shared SBN libraries can read it
    assert 'data "orders"' in text and 'data "targets"' in text and 'data "orders_vs_targets"' in text
    job = read_bundle(text.encode())['job']
    assert job['name'] == 'Sales overview' and job['status'] == 'WIP' and job['ddn_status'] == 'draft' and job['revision'] == 2
    assert [d['name'] for d in job['datasources']] == ['orders', 'targets', 'orders_vs_targets']
    assert [d['name'] for d in job['displays']] == ['By region', 'Targets'] and job['dashboards'][0]['filters'] == [{'column': 'region', 'label': 'region', 'type': 'values', 'widget': 'select'}]


def test_each_job_status_is_written_as_its_ddn_status():
    for status, ddn in (('WIP', 'draft'), ('DRAFT', 'in_progress'), ('PENDING', 'in_review'), ('APPROVED', 'accepted')):
        assert read_bundle(export_job(make_job(status))[0])['job']['ddn_status'] == ddn == st.DDN_STATUS[status]


def test_no_credential_or_installation_detail_is_in_the_file():
    data, info = export_job(make_job())
    text = data.decode()
    for secret in ('sales_ro_SECRET', 'svc-secret-ref', 'eu_only', '7:main', 'tgt1', 'server_id'):
        assert secret not in text, secret
    job = read_bundle(data)['job']
    assert job['connections'] == [{'key': 'pg_prod_sales', 'label': 'pg-prod / sales', 'engine': 'PostgreSQL', 'database_name': 'sales'}]
    orders = job['datasources'][0]
    assert orders['connection'] == 'pg_prod_sales' and 'connection_ref' not in orders and 'account_ref' not in orders
    assert orders['identity'] == 'current_user' and orders['security'] == {'policies': []}
    messages = [r['message'] for r in info['report']]
    assert any('service account is installation-specific' in m for m in messages) and any('policies are held outside' in m for m in messages)
    assert any('only the label, engine and database name' in m for m in messages)


def test_a_round_trip_keeps_datasources_displays_dashboards_and_joins():
    job = make_job()
    plan = plan_import(read_bundle(export_job(job)[0]), '9:other', connections=[dict(CONN, connection_ref='9:other')])
    names = lambda items: [i['name'] for i in items]                       # noqa: E731
    assert names(plan['datasources']) == ['orders', 'targets', 'orders_vs_targets'] and names(plan['displays']) == ['By region', 'Targets']
    orders = plan['datasources'][0]
    assert orders['connection_ref'] == '9:other' and orders['object'] == {'kind': 'table', 'name': 'public.orders'} and orders['cache']['refresh']['triggers'][0]['seconds'] == 900
    assert plan['datasources'][1]['write_actions'] == job['datasources'][1]['write_actions']          # custom write actions survive
    assert plan['datasources'][2]['derived'] == job['datasources'][2]['derived']
    assert plan['displays'][0]['click'] == 'highlight' and plan['displays'][0]['aggregate'] == job['displays'][0]['aggregate']
    assert plan['dashboards'][0]['displays'] == ['By region', 'Targets'] and plan['dashboards'][0]['columns'] == 2


def test_names_stay_distinct_and_every_reference_follows_the_new_name():
    plan = plan_import(read_bundle(export_job(make_job())[0]), '9:other',
                       {'datasources': ['orders', 'targets'], 'displays': ['By region'], 'dashboards': ['Board']}, [dict(CONN, connection_ref='9:other')])
    assert [d['name'] for d in plan['datasources']] == ['orders_2', 'targets_2', 'orders_vs_targets']
    joined = plan['datasources'][2]['derived']
    assert joined['base'] == 'orders_2' and joined['inputs'] == ['orders_2', 'targets_2'] and joined['joins'][0]['source'] == 'targets_2'
    assert joined['joins'][0]['on'][0]['left']['source'] == 'orders_2' and {c['source'] for c in joined['select']} == {'orders_2', 'targets_2'}
    assert [d['datasources'] for d in plan['displays']] == [['orders_2'], ['orders_vs_targets']] and plan['displays'][0]['name'] == 'By region_2'
    assert plan['dashboards'][0]['name'] == 'Board_2' and plan['dashboards'][0]['displays'] == ['By region_2', 'Targets']


def test_a_connection_the_target_job_has_is_kept_and_any_other_reads_through_the_chosen_one():
    own = dict(CONN, connection_ref='9:mine')
    keep = plan_import(read_bundle(export_job(make_job())[0]), '9:other', connections=[own, dict(CONN, connection_ref='9:other', label='other')])
    assert keep['datasources'][0]['connection_ref'] == '9:mine'
    other = plan_import(read_bundle(export_job(make_job())[0]), '9:other', connections=[dict(CONN, connection_ref='9:other', label='other')])
    assert other['datasources'][0]['connection_ref'] == '9:other'
    assert any('no connection of this job matches it' in r['message'] for r in other['report'])


def test_an_approved_job_carries_who_approved_it_and_when_and_importing_it_approves_nothing():
    job = make_job('APPROVED')
    job['approval'] = {'by': 'dalton', 'at': '2026-12-01T10:00:00', 'comment': 'ready'}
    data, info = export_job(job)
    assert read_bundle(data)['job']['approval'] == {'by': 'dalton', 'at': '2026-12-01T10:00:00', 'comment': 'ready'}
    assert any('approved by dalton at 2026-12-01T10:00:00' in r['message'] for r in info['report'])
    plan = plan_import(read_bundle(data), '9:other', connections=[])
    message = next(r['message'] for r in plan['report'] if 'the file shows status APPROVED' in r['message'])
    assert 'approved by dalton' in message and 'is not approved by the file' in message
    assert 'approval' not in read_bundle(export_job(make_job('PENDING'))[0])['job']                  # only an approved job has one


def test_an_approved_job_from_before_approvals_were_recorded_says_so():
    _, info = export_job(make_job('APPROVED'))
    assert any('no approval record exists' in r['message'] for r in info['report'])


def test_what_cannot_be_read_is_refused_or_reported():
    with pytest.raises(BIJobError, match='not a ScratchBird Studio job file'):
        read_bundle(b'version sbnd_v1.00\n')
    with pytest.raises(BIJobError, match='not text'):
        read_bundle(b'\xff\xfe\x00')
    with pytest.raises(BIJobError, match='not supported'):
        text = text_of(make_job())
        assert '""format"":1' in text                                          # quotes inside the quoted record are doubled
        read_bundle(text.replace('""format"":1', '""format"":99').encode())
    broken = json.loads(json.dumps(read_bundle(export_job(make_job())[0])))
    broken['job']['datasources'][0]['mode'] = 'nonsense'
    plan = plan_import(broken, '9:other', connections=[])
    assert any('not imported' in r['message'] and r['level'] == 'skipped' for r in plan['report'])
    assert plan['displays'] == [] and sum('its datasource was not imported' in r['message'] for r in plan['report']) == 2      # both displays lose their data
    assert plan['dashboards'] == [] and any('no display of this dashboard could be imported' in r['message'] for r in plan['report'])
    assert 'orders_vs_targets' not in [d['name'] for d in plan['datasources']]                   # a join whose input is missing is not imported either


def test_the_same_job_always_gives_the_same_file_and_a_change_changes_it():
    assert export_job(make_job())[0] == export_job(make_job())[0]                                  # no random ids: Git sees only real changes
    changed = make_job()
    changed['description'] = 'Weekly, revised'
    assert export_job(changed)[0] != export_job(make_job())[0]
    other = make_job()
    other['job_id'] = 'job-2'
    assert export_job(other)[0] != export_job(make_job())[0]
