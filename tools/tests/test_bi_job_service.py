"""BI jobs in the Firebird configuration store: lifecycle, connections, datasources, revisions, deprecation."""
import pytest
import test_cdeadmin_relational_providers  # noqa: F401

pytest.importorskip('sqlalchemy_firebird', reason='needs the sqlalchemy-firebird dialect (requirements.txt)')
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from pgadmin.model import User, db
from pgadmin.cdeadmin.config_store.baseline import create_baseline
from pgadmin.cdeadmin.config_store.firebird_dialect import config_store_url
from pgadmin.cdeadmin.config_store.seed import seed_baseline
from pgadmin.cdeadmin.bi_jobs import statuses as st
from pgadmin.cdeadmin.bi_jobs.errors import BIJobError, NotPermitted
from pgadmin.cdeadmin.bi_jobs.service import BIJobService, JobConflict, JobFrozen, JobNotFound


@pytest.fixture(scope='module')
def folder(tmp_path_factory):
    # Firebird fixes its lock directory for the process by the first file opened: keep every test file in one folder.
    return tmp_path_factory.mktemp('bijobs')


@pytest.fixture()
def env(folder):
    import uuid
    eng = create_engine(config_store_url(folder / f'cfg-{uuid.uuid4().hex[:8]}.fdb'))
    create_baseline(eng, db.metadata)
    session = Session(eng)
    seed_baseline(session, schema_version=64, email='a@b.co', password_hash='x')
    session.commit()
    other = User(email='c@d.co', username='c@d.co', password='x', active=True, auth_source='ldap')
    session.add(other)
    session.commit()
    first = session.query(User).filter_by(email='a@b.co').one().id
    purged = []
    service = BIJobService(session, purge_cache=lambda job_id, ds: purged.append((job_id, ds['name'])))
    yield service, first, other.id, purged
    session.close()
    eng.dispose()
    import gc
    gc.collect()                       # close any leaked Firebird attachment while its file still exists


CONN = {'connection_ref': '7:main', 'server_id': 7, 'database_target_id': 'tgt1', 'label': 'pg-prod / sales', 'engine': 'PostgreSQL',
        'account_name': 'sales_ro', 'database_name': 'sales'}
DS = {'name': 'orders', 'mode': 'cached', 'connection_ref': '7:main', 'object': {'kind': 'table', 'name': 'public.orders'},
      'columns': [{'name': 'order_id', 'primary_key': True}, {'name': 'amount'}],
      'cache': {'refresh': {'triggers': [{'kind': 'interval', 'seconds': 900}]}}}


def ready(service, user):
    job = service.create(user, name='Sales overview', description='d')
    service.set_connections(user, job['job_id'], [CONN])
    service.set_datasource(user, job['job_id'], DS)
    service.set_display(user, job['job_id'], {'name': 'Orders', 'kind': 'chart', 'profile': 'chart.basic@1', 'datasources': ['orders']})
    return service.get(user, job['job_id'])


def test_a_new_job_is_private_local_and_starts_at_wip(env):
    service, user, other, _ = env
    job = service.create(user, name='  Sales overview  ', tags=['weekly'])
    assert (job['name'], job['type'], job['status'], job['revision'], job['frozen']) == ('Sales overview', 'private_local', 'WIP', 1, False)
    assert job['tags'] == ['weekly'] and job['run_as'] == {'mode': 'current_user', 'account_ref': None}
    with pytest.raises(BIJobError, match='needs a name'):
        service.create(user, name=' ')
    with pytest.raises(BIJobError, match='beta'):
        service.create(user, name='x', type='public_common')
    assert [j['job_id'] for j in service.list(user)] == [job['job_id']]
    assert service.list(other) == []
    with pytest.raises(JobNotFound):
        service.get(other, job['job_id'])                     # a job belongs to its owner until the Common Store exists


def test_connections_datasources_and_displays(env):
    service, user, _, purged = env
    job = ready(service, user)
    assert [c['label'] for c in job['connections']] == ['pg-prod / sales']
    assert job['datasources'][0]['name'] == 'orders' and job['datasources'][0]['cache']['refresh']['triggers'][0]['seconds'] == 900
    assert job['displays'][0]['datasources'] == ['orders']
    with pytest.raises(BIJobError, match='job\'s connections'):
        service.set_datasource(user, job['job_id'], dict(DS, name='x', connection_ref='9:other'))
    with pytest.raises(BIJobError, match='unknown datasource'):
        service.set_display(user, job['job_id'], {'name': 'Bad', 'datasources': ['nope']})
    with pytest.raises(BIJobError, match='datasources still use'):
        service.set_connections(user, job['job_id'], [])
    with pytest.raises(BIJobError, match='displays still use'):
        service.remove_datasource(user, job['job_id'], 'orders')
    local = {'name': 'region_groups', 'mode': 'local', 'writable': True, 'columns': [{'name': 'region', 'type': 'varchar(20)', 'primary_key': True}]}
    after = service.set_datasource(user, job['job_id'], local)
    assert {d['name'] for d in after['datasources']} == {'orders', 'region_groups'}
    service.remove_datasource(user, job['job_id'], 'region_groups')
    assert purged == [(job['job_id'], 'region_groups')]


def test_no_credential_is_ever_stored(env):
    service, user, _, _ = env
    job = service.create(user, name='j')
    with pytest.raises(BIJobError, match='never holds credentials'):
        service.set_connections(user, job['job_id'], [dict(CONN, password='secret')])
    with pytest.raises(BIJobError, match='never holds credentials'):
        service.update(user, job['job_id'], {'parameters': [{'name': 'p', 'token': 'x'}]})
    with pytest.raises(BIJobError, match='never holds credentials'):
        service.set_display(user, job['job_id'], {'name': 'd', 'options': {'api_key': 'x'}})


def test_optimistic_version_check(env):
    service, user, _, _ = env
    job = service.create(user, name='j')
    updated = service.update(user, job['job_id'], {'description': 'new'}, expected_version=job['version'])
    assert updated['version'] == job['version'] + 1
    with pytest.raises(JobConflict):
        service.update(user, job['job_id'], {'description': 'stale'}, expected_version=job['version'])


def test_the_status_lifecycle_with_checks(env):
    service, user, _, _ = env
    job = ready(service, user)
    jid = job['job_id']
    assert service.move_status(user, jid, 'DRAFT')['status'] == 'DRAFT'
    names = {c['name']: c for c in service.checks(user, jid)}
    assert names['Every display resolves to a datasource']['ok'] and names['No credentials in the job file']['ok']
    assert service.move_status(user, jid, 'PENDING')['status'] == 'PENDING'
    assert service.move_status(user, jid, 'DRAFT')['status'] == 'DRAFT'           # sent back
    service.move_status(user, jid, 'PENDING')
    approved = service.move_status(user, jid, 'APPROVED')
    assert approved['status'] == 'APPROVED' and approved['frozen'] and approved['deprecation_proposal'] is None
    with pytest.raises(JobFrozen):
        service.update(user, jid, {'description': 'edit'})
    with pytest.raises(JobFrozen):
        service.set_datasource(user, jid, dict(DS, name='more'))
    with pytest.raises(st.StatusError):
        service.move_status(user, jid, 'DRAFT')


def test_a_failing_check_blocks_review(env):
    service, user, _, _ = env
    job = service.create(user, name='j')
    service.set_connections(user, job['job_id'], [CONN])
    service.set_datasource(user, job['job_id'], dict(DS, identity='as_user', account_ref='svc'))     # no project yet
    service.move_status(user, job['job_id'], 'DRAFT')
    with pytest.raises(st.StatusError, match='needs an attached project'):
        service.move_status(user, job['job_id'], 'PENDING')
    service.attach_project(user, job['job_id'], 'proj-1')
    assert service.move_status(user, job['job_id'], 'PENDING')['status'] == 'PENDING'


def test_a_policy_can_forbid_a_move(env):
    service, user, _, _ = env
    service.policy = st.DenyPolicy({'status:PENDING->APPROVED'})
    job = ready(service, user)
    for target in ('DRAFT', 'PENDING'):
        service.move_status(user, job['job_id'], target)
    with pytest.raises(st.StatusError, match='Policy'):
        service.move_status(user, job['job_id'], 'APPROVED')


def test_a_revision_goes_through_the_process_and_the_old_job_is_deprecated(env):
    service, user, _, _ = env
    job = ready(service, user)
    jid = job['job_id']
    for target in ('DRAFT', 'PENDING', 'APPROVED'):
        service.move_status(user, jid, target)
    with pytest.raises(st.StatusError, match='approved job has revisions'):
        service.new_revision(user, service.create(user, name='other')['job_id'])
    rev = service.new_revision(user, jid)
    assert rev['status'] == 'WIP' and rev['revision'] == 2 and rev['revision_of'] == {'job_id': jid, 'revision': 1}
    assert rev['job_id'] != jid and [c['label'] for c in rev['connections']] == ['pg-prod / sales'] and rev['datasources'][0]['name'] == 'orders'
    for target in ('DRAFT', 'PENDING'):
        service.move_status(user, rev['job_id'], target)
    done = service.move_status(user, rev['job_id'], 'APPROVED')
    proposal = done['deprecation_proposal']
    assert proposal['job_id'] == jid and proposal['replacement_job_id'] == rev['job_id']
    old = service.confirm_deprecation(user, jid, target_kind='replacement', replacement_job_id=rev['job_id'], reason='newer')
    assert old['deprecated'] == {'target_kind': 'replacement', 'replacement_job_id': rev['job_id'], 'reason': 'newer'}
    live = {j['job_id'] for j in service.list(user, include_deprecated=False)}
    assert rev['job_id'] in live and jid not in live
    with pytest.raises(JobFrozen):
        service.delete(user, jid)                                          # approved jobs are deprecated, never deleted


def test_archive_deprecation_and_its_rules(env):
    service, user, _, _ = env
    job = ready(service, user)
    with pytest.raises(BIJobError, match='only an approved job'):
        service.confirm_deprecation(user, job['job_id'], target_kind='archive')
    for target in ('DRAFT', 'PENDING', 'APPROVED'):
        service.move_status(user, job['job_id'], target)
    assert service.confirm_deprecation(user, job['job_id'], target_kind='archive')['deprecated']['target_kind'] == 'archive'
    with pytest.raises(st.StatusError):
        service.confirm_deprecation(user, job['job_id'], target_kind='replacement')       # a replacement needs its job


def test_delete_removes_a_job_its_connections_and_its_caches(env):
    service, user, _, purged = env
    job = ready(service, user)
    service.delete(user, job['job_id'])
    assert service.list(user) == [] and purged == [(job['job_id'], 'orders')]
    with pytest.raises(JobNotFound):
        service.get(user, job['job_id'])


def test_run_as_and_project_link(env):
    service, user, _, _ = env
    job = service.create(user, name='j')
    assert service.set_run_as(user, job['job_id'], 'as_user', 'svc-reporting')['run_as'] == {'mode': 'as_user', 'account_ref': 'svc-reporting'}
    with pytest.raises(BIJobError, match='service account'):
        service.set_run_as(user, job['job_id'], 'as_user')
    assert service.set_run_as(user, job['job_id'], 'current_user')['run_as']['account_ref'] is None
    assert service.attach_project(user, job['job_id'], 'proj-9')['project_ref'] == 'proj-9'
    assert service.list(user, project_ref='proj-9')[0]['job_id'] == job['job_id']


def test_displays_are_validated_and_replaced_by_name(env):
    service, user, _, _ = env
    job = ready(service, user)
    jid = job['job_id']
    after = service.set_display(user, jid, {'name': 'Orders', 'chart_type': 'bar', 'datasources': ['orders'], 'mapping': {'x': 'order_id'}})
    assert [d['name'] for d in after['displays']] == ['Orders'] and after['displays'][0]['chart_type'] == 'bar'
    first_id = after['displays'][0]['id']
    again = service.set_display(user, jid, {'name': 'Orders', 'chart_type': 'line', 'datasources': ['orders']})
    assert len(again['displays']) == 1 and again['displays'][0]['id'] == first_id and again['displays'][0]['chart_type'] == 'line'
    with pytest.raises(BIJobError, match='chart type'):
        service.set_display(user, jid, {'name': 'X', 'chart_type': 'nope', 'datasources': ['orders']})
    assert service.remove_display(user, jid, 'Orders')['displays'] == []
    with pytest.raises(JobNotFound):
        service.remove_display(user, jid, 'Orders')


def test_dashboards_are_stored_and_protect_their_displays(env):
    service, user, _, _ = env
    jid = ready(service, user)['job_id']
    service.set_display(user, jid, {'name': 'Orders', 'chart_type': 'table', 'datasources': ['orders']})
    after = service.set_dashboard(user, jid, {'name': 'Ops', 'displays': ['Orders']})
    assert [b['name'] for b in after['dashboards']] == ['Ops']
    again = service.set_dashboard(user, jid, {'name': 'Ops', 'displays': ['Orders'], 'columns': 1})
    assert len(again['dashboards']) == 1 and again['dashboards'][0]['id'] == after['dashboards'][0]['id']
    with pytest.raises(BIJobError, match='dashboards still show'):
        service.remove_display(user, jid, 'Orders')
    assert service.remove_dashboard(user, jid, 'Ops')['dashboards'] == []
    assert service.remove_display(user, jid, 'Orders')['displays'] == []


def test_superset_import_applies_in_one_step_and_dry_run_changes_nothing(env):
    from test_bi_superset_import import bundle
    service, user, _, _ = env
    job = ready(service, user)
    jid = job['job_id']
    ref = service.s.query(service.Conn).filter_by(job_id=jid).first().connection_ref
    before = service.get(user, jid)
    dry = service.import_superset(user, jid, bundle(), ref, apply=False)
    assert dry['applied'] is False and dry['counts']['dashboards'] == 1 and dry['job'] is None
    assert service.get(user, jid)['datasources'] == before['datasources']
    done = service.import_superset(user, jid, bundle(), ref)
    assert done['applied'] and [d['name'] for d in done['job']['dashboards']] == ['Ops board']
    assert all(d.get('id') for d in done['job']['displays'])
    again = service.import_superset(user, jid, bundle(), ref)                       # imports are additive; names stay distinct
    assert [d['name'] for d in again['job']['dashboards']] == ['Ops board', 'Ops board_2']
    with pytest.raises(BIJobError, match='job\'s connections'):
        service.import_superset(user, jid, bundle(), 'not-a-connection')


def test_metabase_import_goes_through_the_same_checked_additive_path(env):
    from test_bi_metabase_import import serialization
    service, user, _, _ = env
    jid = ready(service, user)['job_id']
    ref = service.s.query(service.Conn).filter_by(job_id=jid).first().connection_ref
    dry = service.import_bundle(user, jid, 'metabase', serialization(), ref, apply=False)
    assert dry['job'] is None and dry['counts'] == {'datasources': 1, 'displays': 3, 'dashboards': 1}
    done = service.import_bundle(user, jid, 'metabase', serialization(), ref)
    assert [d['name'] for d in done['job']['dashboards']] == ['Sales board']
    assert any(d.get('aggregate') == {'function': 'sum', 'value': 'TOTAL'} for d in done['job']['displays'])
    with pytest.raises(BIJobError, match='superset, metabase or ddn'):
        service.import_bundle(user, jid, 'tableau', b'', ref)


def test_export_bundle_returns_a_readable_zip_and_refuses_unknown_targets(env):
    import base64, io, zipfile
    service, user, _, _ = env
    jid = ready(service, user)['job_id']
    service.set_display(user, jid, {'name': 'Orders', 'chart_type': 'table', 'datasources': ['orders']})
    out = service.export_bundle(user, jid, 'superset')
    names = zipfile.ZipFile(io.BytesIO(base64.b64decode(out['content_b64']))).namelist()
    assert out['filename'].endswith('.zip') and out['counts']['charts'] == 1 and any(n.endswith('metadata.yaml') for n in names)
    assert out['size'] > 0
    mb = service.export_bundle(user, jid, 'metabase')
    mb_names = zipfile.ZipFile(io.BytesIO(base64.b64decode(mb['content_b64']))).namelist()
    assert mb['counts']['charts'] == 1 and any('/cards/' in n for n in mb_names)
    with pytest.raises(BIJobError, match='target'):
        service.export_bundle(user, jid, 'tableau')


def test_conversion_of_earlier_designs_is_additive_and_checks_the_connection(env):
    from test_bi_legacy_convert import item, question, sb
    service, user, _, _ = env
    jid = ready(service, user)['job_id']
    ref = service.s.query(service.Conn).filter_by(job_id=jid).first().connection_ref
    q = question('Orders by status', sb({'function': 'count', 'column': None, 'alias': 'n'}))
    designs = [dict(item('q1', 'Orders by status', q), kind='question')]
    dry = service.convert_legacy(user, jid, designs, ref, apply=False)
    assert dry['job'] is None and dry['counts'] == {'datasources': 1, 'displays': 1, 'dashboards': 0}
    done = service.convert_legacy(user, jid, designs, ref)
    assert [d['name'] for d in done['job']['displays']][-1] == 'Orders by status' and done['applied']
    again = service.convert_legacy(user, jid, designs, ref)
    assert [d['name'] for d in again['job']['displays']][-1] == 'Orders by status_2'
    with pytest.raises(BIJobError, match='job\'s connections'):
        service.convert_legacy(user, jid, designs, 'nope')


def joined_raw(**over):
    d = {'kind': 'join', 'base': 'orders', 'joins': [{'source': 'targets', 'type': 'left', 'cardinality': 'many_to_one',
                                                       'on': [{'left': {'source': 'orders', 'column': 'order_id'}, 'right': {'source': 'targets', 'column': 'order_id'}}]}],
         'select': [{'source': 'orders', 'column': 'amount'}, {'source': 'targets', 'column': 'target'}]}
    d.update(over)
    return {'name': 'orders_vs_targets', 'mode': 'joined', 'derived': d}


def test_a_joined_datasource_is_checked_against_the_jobs_datasources(env):
    service, user, _, _ = env
    jid = ready(service, user)['job_id']
    with pytest.raises(BIJobError, match='not in this job'):
        service.set_datasource(user, jid, joined_raw())
    service.set_datasource(user, jid, {'name': 'targets', 'mode': 'cached', 'connection_ref': '7:main', 'object': {'kind': 'table', 'name': 'public.targets'},
                                       'columns': [{'name': 'order_id', 'type': 'integer'}, {'name': 'target', 'type': 'integer'}]})
    ok = service.set_datasource(user, jid, joined_raw())
    j = next(d for d in ok['datasources'] if d['name'] == 'orders_vs_targets')
    assert j['mode'] == 'joined' and j['derived']['inputs'] == ['orders', 'targets'] and j['connection_ref'] is None
    assert [(c['name'], c['type']) for c in j['columns']] == [('amount', ''), ('target', 'integer')]              # types come from the inputs
    with pytest.raises(BIJobError, match='not in datasource'):
        service.set_datasource(user, jid, joined_raw(select=[{'source': 'orders', 'column': 'nope'}]))
    with pytest.raises(BIJobError, match='not in datasource'):
        service.set_datasource(user, jid, joined_raw(joins=[dict(joined_raw()['derived']['joins'][0], on=[
            {'left': {'source': 'orders', 'column': 'order_id'}, 'right': {'source': 'targets', 'column': 'missing'}}])]))


def test_a_live_input_security_or_a_joined_input_cannot_be_joined(env):
    service, user, _, _ = env
    jid = ready(service, user)['job_id']
    base = {'connection_ref': '7:main', 'object': {'kind': 'table', 'name': 'public.targets'}, 'columns': [{'name': 'order_id', 'type': 'integer'}, {'name': 'target'}]}
    service.set_datasource(user, jid, dict(base, name='targets', mode='live'))
    with pytest.raises(BIJobError, match='is live'):
        service.set_datasource(user, jid, joined_raw())
    service.set_datasource(user, jid, dict(base, name='targets', mode='cached', security={'policies': ['eu_only']}))
    with pytest.raises(BIJobError, match='row or column security'):
        service.set_datasource(user, jid, joined_raw())
    service.set_datasource(user, jid, dict(base, name='targets', mode='cached', columns=[{'name': 'order_id'}, {'name': 'target', 'hidden': True}]))
    with pytest.raises(BIJobError, match='hidden or redacted'):
        service.set_datasource(user, jid, joined_raw())
    service.set_datasource(user, jid, dict(base, name='targets', mode='cached'))
    service.set_datasource(user, jid, joined_raw())
    nested = joined_raw(base='orders_vs_targets', joins=[{'source': 'orders', 'on': [
        {'left': {'source': 'orders_vs_targets', 'column': 'amount'}, 'right': {'source': 'orders', 'column': 'order_id'}}]}],
        select=[{'source': 'orders_vs_targets', 'column': 'amount'}])
    nested['name'] = 'nested'
    with pytest.raises(BIJobError, match='is itself a join'):
        service.set_datasource(user, jid, nested)


def test_an_input_of_a_join_cannot_be_removed_and_the_preview_shows_the_sql(env):
    service, user, _, _ = env
    jid = ready(service, user)['job_id']
    service.set_datasource(user, jid, {'name': 'targets', 'mode': 'cached', 'connection_ref': '7:main', 'object': {'kind': 'table', 'name': 'public.targets'},
                                       'columns': [{'name': 'order_id', 'type': 'integer'}, {'name': 'target'}]})
    preview = service.preview_join(user, jid, joined_raw())
    assert preview['sql'].startswith('SELECT "orders"."amount" AS "amount", "targets"."target" AS "target"\nFROM "orders" "orders"\nLEFT JOIN "targets"')
    assert [c['name'] for c in preview['columns']] == ['amount', 'target']
    assert [d['name'] for d in service.get(user, jid)['datasources']] == ['orders', 'targets']                  # nothing was saved
    service.set_datasource(user, jid, joined_raw())
    with pytest.raises(BIJobError, match='joined datasources still use it: orders_vs_targets'):
        service.remove_datasource(user, jid, 'targets')
    service.set_display(user, jid, {'name': 'J', 'chart_type': 'table', 'datasources': ['orders_vs_targets']})
    with pytest.raises(BIJobError, match='displays still use it'):
        service.remove_datasource(user, jid, 'orders_vs_targets')
    service.remove_display(user, jid, 'J')
    names = [d['name'] for d in service.remove_datasource(user, jid, 'orders_vs_targets')['datasources']]
    assert names == ['orders', 'targets'] and service.remove_datasource(user, jid, 'targets')['datasources'][0]['name'] == 'orders'


def test_a_job_file_goes_out_and_comes_back_through_the_service(env):
    import base64
    service, user, _, _ = env
    jid = ready(service, user)['job_id']
    service.set_display(user, jid, {'name': 'Orders', 'chart_type': 'table', 'datasources': ['orders']})
    out = service.export_bundle(user, jid, 'ddn')
    data = base64.b64decode(out['content_b64'])
    assert out['filename'].endswith('.sbnd') and out['media_type'] == 'text/plain' and data.startswith(b'version sbnd_v1.00')
    assert b'pg-prod' in data and b'sales_ro' not in data                                         # the connection label, never its account
    other = service.create(user, name='Copy')['job_id']
    service.set_connections(user, other, [dict(CONN, connection_ref='8:main', label='another')])
    dry = service.import_bundle(user, other, 'ddn', data, '8:main', apply=False)
    assert dry['job'] is None and dry['counts'] == {'datasources': 1, 'displays': 1, 'dashboards': 0}
    done = service.import_bundle(user, other, 'ddn', data, '8:main')
    assert done['job']['status'] == 'WIP' and done['job']['datasources'][0]['connection_ref'] == '8:main' and done['job']['displays'][0]['name'] == 'Orders'
    with pytest.raises(BIJobError, match='not a ScratchBird Studio job file'):
        service.import_bundle(user, other, 'ddn', b'nothing', '8:main')


def test_approving_a_job_records_who_and_when_and_a_new_revision_starts_without_it(env):
    import base64
    service, user, _, _ = env
    jid = ready(service, user)['job_id']
    assert service.get(user, jid)['approval'] is None
    for target in ('DRAFT', 'PENDING'):
        assert service.move_status(user, jid, target)['approval'] is None                     # nothing is recorded before approval
    approved = service.move_status(user, jid, 'APPROVED', comment='checked the numbers')
    approval = approved['approval']
    assert approval['by'] == 'a@b.co' and approval['comment'] == 'checked the numbers' and approval['at'].startswith('20')
    assert service.get(user, jid)['approval'] == approval                                    # kept with the frozen job
    out = service.export_bundle(user, jid, 'ddn')
    assert b'a@b.co' in base64.b64decode(out['content_b64']) and any('approved by a@b.co' in r['message'] for r in out['report'])
    rev = service.new_revision(user, jid)
    assert rev['status'] == 'WIP' and rev['approval'] is None
    assert service.get(user, jid)['approval'] == approval                                    # the approved original is untouched


# ---- Git history ---------------------------------------------------------------------------------------------------------
def _git_repo(path):
    import subprocess
    path.mkdir(parents=True)
    subprocess.run(['git', 'init', '--initial-branch', 'main', str(path)], capture_output=True, check=True)
    return path


def test_git_settings_are_stored_per_scope_and_the_most_specific_scope_wins(env):
    service, user, _, _ = env
    assert service.effective_git('sales')['enabled'] is False                                    # off until someone turns it on
    service.set_git_settings('application', 'ignored', {'enabled': True, 'repository': '/repos/all', 'directory': 'jobs'})
    service.set_git_settings('project', 'sales', {'repository': '/repos/sales', 'commit_on_status': False})
    service.set_git_settings('project_override', 'sales', {'directory': 'bi'})
    assert service.git_settings('application') == {'enabled': True, 'repository': '/repos/all', 'directory': 'jobs'}
    assert service.effective_git('sales') == {'enabled': True, 'repository': '/repos/sales', 'branch': 'main', 'directory': 'bi', 'commit_on_status': False, 'remote': ''}
    assert service.effective_git('other')['repository'] == '/repos/all' and service.effective_git(None)['directory'] == 'jobs'
    service.set_git_settings('project', 'sales', {'branch': 'release'})                           # a scope is replaced as a whole
    assert service.git_settings('project', 'sales') == {'branch': 'release'}
    with pytest.raises(BIJobError, match='scope must be one of'):
        service.set_git_settings('job', 'x', {})
    with pytest.raises(BIJobError, match='needs the project'):
        service.set_git_settings('project', '', {})
    with pytest.raises(BIJobError, match='credential'):
        service.set_git_settings('application', '', {'token': 'x'})


def test_a_job_is_committed_to_its_repository_with_status_and_approver_and_listed_in_its_history(env, tmp_path):
    import subprocess
    service, user, _, _ = env
    jid = ready(service, user)['job_id']
    with pytest.raises(BIJobError, match='not turned on'):
        service.commit_to_git(user, jid)
    assert service.git_history(user, jid) == {'enabled': False, 'commits': []}
    repo = _git_repo(tmp_path / 'sales-repo')
    service.set_git_settings('application', '', {'enabled': True, 'repository': str(repo), 'commit_on_status': False})
    first = service.commit_to_git(user, jid, message='first save')
    assert first['state'] == 'committed' and first['path'] == f'jobs/{jid}.sbnd' and first['repository'] == str(repo)
    assert (repo / first['path']).read_text().startswith('version sbnd_v1.00')
    assert service.commit_to_git(user, jid)['state'] == 'unchanged'
    service.update(user, jid, {'description': 'changed'})
    for target in ('DRAFT', 'PENDING'):
        assert service.move_status(user, jid, target)['git'] is None                              # status commits are off here
    service.commit_to_git(user, jid, trigger='manual')
    service.move_status(user, jid, 'APPROVED', comment='ok')
    approved = service.commit_to_git(user, jid, trigger='approved')
    log = service.git_history(user, jid)
    assert log['enabled'] and log['path'] == first['path'] and [c['status'] for c in log['commits']] == ['APPROVED', 'PENDING', 'WIP']
    assert log['commits'][0]['commit'] == approved['commit'] and log['commits'][0]['approved_by'] == 'a@b.co' and log['commits'][-1]['subject'].endswith('first save [WIP]')
    assert subprocess.run(['git', '-C', str(repo), 'remote'], capture_output=True, text=True).stdout.strip() == ''     # nothing was ever pushed anywhere


def test_a_status_change_commits_when_switched_on_and_a_git_failure_never_blocks_it(env, tmp_path):
    service, user, _, _ = env
    jid = ready(service, user)['job_id']
    repo = _git_repo(tmp_path / 'repo')
    service.set_git_settings('application', '', {'enabled': True, 'repository': str(repo)})       # commit_on_status defaults to on
    moved = service.move_status(user, jid, 'DRAFT')
    assert moved['status'] == 'DRAFT' and moved['git']['state'] == 'committed' and moved['git']['trigger'] == 'status DRAFT'
    assert [c['status'] for c in service.git_history(user, jid)['commits']] == ['DRAFT']
    service.set_git_settings('application', '', {'enabled': True, 'repository': str(tmp_path / 'missing')})
    blocked = service.move_status(user, jid, 'PENDING')
    assert blocked['status'] == 'PENDING' and blocked['git']['state'] == 'failed' and 'does not exist' in blocked['git']['error']
    assert service.get(user, jid)['status'] == 'PENDING'                                         # the move stood
    service.set_git_settings('application', '', {'enabled': True, 'repository': str(repo), 'commit_on_status': False})
    assert service.move_status(user, jid, 'DRAFT')['git'] is None


def test_without_a_repository_the_product_keeps_one_per_project_or_a_personal_one(env, tmp_path):
    service, user, _, _ = env
    service.git_root = tmp_path / 'managed'
    service.set_git_settings('application', '', {'enabled': True})
    alone = ready(service, user)['job_id']
    result = service.commit_to_git(user, alone)
    assert result['repository'] == str(tmp_path / 'managed' / f'user-{user}') and result['state'] == 'committed'
    attached = service.create(user, name='In a project')['job_id']
    service.attach_project(user, attached, 'regional-sales')
    assert service.commit_to_git(user, attached)['repository'] == str(tmp_path / 'managed' / 'project-regional-sales')
    other = service.create(user, name='Second in the project')['job_id']
    service.attach_project(user, other, 'regional-sales')
    service.commit_to_git(user, other)                                                           # a project keeps its components in one repository
    assert len(service.git_history(user, attached)['commits']) == 1 and len(service.git_history(user, other)['commits']) == 1
    assert (tmp_path / 'managed' / 'project-regional-sales' / 'jobs' / f'{attached}.sbnd').exists()
    assert (tmp_path / 'managed' / 'project-regional-sales' / 'jobs' / f'{other}.sbnd').exists()
    service.git_root = None
    with pytest.raises(BIJobError, match='no managed repository location'):
        service.commit_to_git(user, alone)


def test_only_the_owner_can_commit_or_read_the_history_of_a_job(env, tmp_path):
    service, user, other_user, _ = env
    jid = ready(service, user)['job_id']
    service.set_git_settings('application', '', {'enabled': True, 'repository': str(_git_repo(tmp_path / 'r'))})
    with pytest.raises(JobNotFound):
        service.commit_to_git(other_user, jid)
    with pytest.raises(JobNotFound):
        service.git_history(other_user, jid)


# ---- Git credentials and remote operations -------------------------------------------------------------------------------
KEY = 'a-test-vault-key-0123456789abcdef'


def _bare(path):
    import subprocess
    subprocess.run(['git', 'init', '--bare', '--initial-branch', 'main', str(path)], capture_output=True, check=True)
    return path


def test_a_git_credential_is_the_users_own_encrypted_and_never_returned(env):
    service, user, other, _ = env
    service.crypt_key = lambda: (True, KEY)
    saved = service.save_git_credential(user, 'Git.Example.com', 'dalton', 'S3CRET-TOKEN', 'token')
    assert saved == {'host': 'git.example.com', 'username': 'dalton', 'kind': 'token', 'updated_at': saved['updated_at']} and 'S3CRET' not in str(saved)
    assert 'S3CRET' not in str(service.git_credentials(user))
    stored = service.s.query(service.GitCredential).one().secret
    assert b'S3CRET-TOKEN' not in (stored if isinstance(stored, bytes) else str(stored).encode())                # encrypted at rest
    assert service._credential(user, {'kind': 'https', 'host': 'git.example.com'}) == {'username': 'dalton', 'secret': 'S3CRET-TOKEN'}
    assert service._credential(other, {'kind': 'https', 'host': 'git.example.com'}) is None                        # it belongs to this user alone
    assert service._credential(user, {'kind': 'local', 'host': None}) is None and service._credential(user, {'kind': 'https', 'host': 'other.example.org'}) is None
    service.save_git_credential(user, 'git.example.com', 'dalton2', 'NEW-SECRET', 'password')                      # one per user and host: replaced
    assert [(c['host'], c['username'], c['kind']) for c in service.git_credentials(user)] == [('git.example.com', 'dalton2', 'password')]
    assert service._credential(user, {'kind': 'https', 'host': 'git.example.com'})['secret'] == 'NEW-SECRET'
    service.delete_git_credential(user, 'git.example.com')
    assert service.git_credentials(user) == []
    with pytest.raises(JobNotFound):
        service.delete_git_credential(user, 'git.example.com')


def test_git_credentials_are_refused_when_invalid_or_the_vault_is_locked_or_the_key_is_wrong(env):
    service, user, _, _ = env
    service.crypt_key = lambda: (True, KEY)
    for args, message in ((('https://git.example.com', 'u', 's', 'token'), 'host name only'), (('git.example.com', 'u', 's', 'cookie'), 'token or password'),
                          (('git.example.com', 'u', '', 'token'), 'empty or not valid'), (('git.example.com', 'u', 'a\nb', 'token'), 'empty or not valid'),
                          (('git.example.com', 'u\nx', 's', 'token'), 'user name is not valid')):
        with pytest.raises(BIJobError, match=message):
            service.save_git_credential(user, *args)
    service.save_git_credential(user, 'git.example.com', 'u', 'secret', 'token')
    service.crypt_key = lambda: (False, None)
    with pytest.raises(BIJobError, match='vault is locked'):
        service.save_git_credential(user, 'git.example.com', 'u', 'secret', 'token')
    with pytest.raises(BIJobError, match='vault is locked'):
        service._credential(user, {'kind': 'https', 'host': 'git.example.com'})
    service.crypt_key = lambda: (True, 'a-different-vault-key-0123456789ab')
    with pytest.raises(BIJobError, match='could not be unlocked') as caught:
        service._credential(user, {'kind': 'https', 'host': 'git.example.com'})
    assert 'secret' not in str(caught.value)


def test_a_job_repository_is_pulled_and_pushed_only_on_request_and_never_by_a_status_change(env, tmp_path):
    import subprocess
    service, user, _, _ = env
    remote = _bare(tmp_path / 'origin.git')
    work = tmp_path / 'work'
    jid = ready(service, user)['job_id']
    subprocess.run(['git', 'init', '--initial-branch', 'main', str(work)], capture_output=True, check=True)
    service.set_git_settings('application', '', {'enabled': True, 'repository': str(work), 'remote': str(remote)})
    moved = service.move_status(user, jid, 'DRAFT')                                                              # commits locally ...
    assert moved['git']['state'] == 'committed'
    tip = subprocess.run(['git', '-C', str(remote), 'rev-parse', '--verify', '-q', 'main'], capture_output=True, text=True)
    assert tip.returncode != 0                                                                                    # ... and sent nothing anywhere
    assert service.git_push(user, jid)['state'] == 'pushed'
    assert subprocess.run(['git', '-C', str(remote), 'log', '--format=%s', 'main'], capture_output=True, text=True).stdout.strip().startswith(f'job(Sales overview): status DRAFT')
    assert service.git_push(user, jid)['state'] == 'current'
    other = tmp_path / 'other'
    cloned = service.clone_repository(user, str(remote), str(other))
    assert cloned['branch'] == 'main' and (other / 'jobs' / f'{jid}.sbnd').exists()
    service.set_git_settings('application', '', {'enabled': True, 'repository': str(other), 'remote': str(remote)})
    assert service.git_pull(user, jid)['state'] == 'current'


def test_remote_operations_say_what_is_missing(env, tmp_path):
    service, user, _, _ = env
    jid = ready(service, user)['job_id']
    with pytest.raises(BIJobError, match='not turned on'):
        service.git_push(user, jid)
    service.set_git_settings('application', '', {'enabled': True})
    with pytest.raises(BIJobError, match='repository folder of your own'):
        service.git_push(user, jid)                                                                               # a managed repository is local-only
    work = tmp_path / 'w'
    service.set_git_settings('application', '', {'enabled': True, 'repository': str(work)})
    with pytest.raises(BIJobError, match='no remote is set'):
        service.git_pull(user, jid)
    service.set_git_settings('application', '', {'enabled': True, 'repository': str(work), 'remote': str(tmp_path / 'origin.git')})
    with pytest.raises(BIJobError, match='does not exist'):
        service.git_pull(user, jid)


def test_the_saved_credential_for_the_remotes_host_is_what_reaches_git(env, tmp_path, monkeypatch):
    from pgadmin.cdeadmin.bi_jobs import git_store
    service, user, _, _ = env
    service.crypt_key = lambda: (True, KEY)
    jid = ready(service, user)['job_id']
    work = tmp_path / 'w'
    import subprocess
    subprocess.run(['git', 'init', '--initial-branch', 'main', str(work)], capture_output=True, check=True)
    seen = []
    monkeypatch.setattr(git_store, 'push', lambda root, remote, branch, credential=None: seen.append((remote['url'], credential)) or {'state': 'pushed', 'branch': branch})
    service.set_git_settings('application', '', {'enabled': True, 'repository': str(work), 'remote': 'https://git.example.com/team/jobs.git'})
    service.git_push(user, jid)
    service.save_git_credential(user, 'git.example.com', 'dalton', 'S3CRET', 'token')
    service.git_push(user, jid)
    service.save_git_credential(user, 'other.example.org', 'x', 'WRONG-HOST', 'token')
    assert seen == [('https://git.example.com/team/jobs.git', None), ('https://git.example.com/team/jobs.git', {'username': 'dalton', 'secret': 'S3CRET'})]


def test_a_job_is_restored_from_its_history_as_a_new_job_and_the_original_is_untouched(env, tmp_path):
    service, user, other_user, _ = env
    jid = ready(service, user)['job_id']
    service.set_git_settings('application', '', {'enabled': True, 'repository': str(_git_repo(tmp_path / 'r')), 'commit_on_status': False})
    first = service.commit_to_git(user, jid, message='with Orders')['commit']
    service.set_display(user, jid, {'name': 'Second', 'chart_type': 'table', 'datasources': ['orders']})
    service.update(user, jid, {'description': 'changed since'})
    service.commit_to_git(user, jid, message='with Second')
    before = service.get(user, jid)
    restored = service.restore_from_git(user, jid, first[:10])
    new = restored['job']
    assert new['job_id'] != jid and new['name'] == f'Sales overview (restored {first[:8]})' and new['status'] == 'WIP' and restored['commit'] == first[:8]
    assert [d['name'] for d in new['displays']] == ['Orders'] and [d['name'] for d in new['datasources']] == ['orders']          # the older content
    assert [c['connection_ref'] for c in new['connections']] == ['7:main'] and new['datasources'][0]['connection_ref'] == '7:main'
    assert restored['counts'] == {'datasources': 1, 'displays': 1, 'dashboards': 0}
    after = service.get(user, jid)
    assert after['version'] == before['version'] and [d['name'] for d in after['displays']] == ['Orders', 'Second']             # the original is as it was
    for target in ('DRAFT', 'PENDING', 'APPROVED'):
        service.move_status(user, jid, target)
    assert service.restore_from_git(user, jid, first)['job']['status'] == 'WIP'                                                   # an approved job can be restored from too
    assert service.get(user, jid)['status'] == 'APPROVED'
    with pytest.raises(JobNotFound):
        service.restore_from_git(other_user, jid, first)


def test_a_restore_that_cannot_be_done_leaves_no_job_behind(env, tmp_path):
    service, user, _, _ = env
    jid = ready(service, user)['job_id']
    service.set_git_settings('application', '', {'enabled': True, 'repository': str(_git_repo(tmp_path / 'r')), 'commit_on_status': False})
    commit = service.commit_to_git(user, jid)['commit']
    names = lambda: sorted(j['name'] for j in service.list(user))                              # noqa: E731
    before = names()
    with pytest.raises(BIJobError, match='did not change this job'):
        service.restore_from_git(user, jid, '0' * 40)
    service.s.query(service.Conn).filter_by(job_id=jid).delete()
    service.s.commit()
    with pytest.raises(BIJobError, match='no connection to read'):
        service.restore_from_git(user, jid, commit)
    assert names() == before                                                                    # nothing was created by the refused attempts


# ---- project attachment --------------------------------------------------------------------------------------------------
LEVELS = {'sales': 'editor', 'readonly': 'viewer', 'lead': 'manager', 'mine': 'owner'}


def test_a_job_attaches_only_to_a_project_the_user_may_add_to_and_detaches_freely(env):
    service, user, _, _ = env
    service.project_access = LEVELS.get
    jid = ready(service, user)['job_id']
    assert service.attach_project(user, jid, 'sales')['project_ref'] == 'sales'
    assert service.attach_project(user, jid, 'mine')['project_ref'] == 'mine'
    for denied in ('readonly', 'someone-elses', 'nonexistent'):
        with pytest.raises(NotPermitted, match='editor access'):
            service.attach_project(user, jid, denied)
    assert service.get(user, jid)['project_ref'] == 'mine'                                       # a refused attach changes nothing
    for bad in ('../x', 'a b', '-x', 'x' * 81):
        with pytest.raises(BIJobError, match='not valid'):
            service.attach_project(user, jid, bad)
    assert service.attach_project(user, jid, '')['project_ref'] is None                          # detaching needs no project access
    service.project_access = lambda key: None
    assert service.attach_project(user, jid, None)['project_ref'] is None


def test_a_job_that_lost_its_project_stops_using_the_projects_repository(env, tmp_path):
    service, user, _, _ = env
    service.project_access = LEVELS.get
    service.git_root = tmp_path / 'managed'
    service.set_git_settings('application', '', {'enabled': True})
    jid = ready(service, user)['job_id']
    service.attach_project(user, jid, 'sales')
    assert service.commit_to_git(user, jid)['repository'].endswith('project-sales')
    service.project_access = {'sales': 'viewer'}.get                                              # the user's access was reduced meanwhile
    with pytest.raises(NotPermitted, match='editor access'):
        service.commit_to_git(user, jid)
    assert service.move_status(user, jid, 'DRAFT')['git']['state'] == 'failed'                   # reported, and the move stood
    assert service.get(user, jid)['status'] == 'DRAFT'
    service.attach_project(user, jid, None)
    assert service.commit_to_git(user, jid)['repository'].endswith(f'user-{user}')              # detached: back to the personal repository


def test_a_project_reads_the_identity_and_status_of_its_jobs_and_never_their_content(env):
    service, user, other_user, _ = env
    service.project_access = LEVELS.get
    a = ready(service, user)['job_id']
    b = service.create(user, name='Second')['job_id']
    elsewhere = service.create(user, name='Elsewhere')['job_id']
    service.attach_project(user, a, 'sales')
    service.attach_project(user, b, 'sales')
    service.attach_project(user, elsewhere, 'mine')
    for target in ('DRAFT', 'PENDING', 'APPROVED'):
        service.move_status(user, a, target)
    rows = {r['name']: r for r in service.jobs_of_project(user, 'sales')}
    assert set(rows) == {'Sales overview', 'Second'}                                             # only the jobs attached to that project
    assert rows['Sales overview']['status'] == 'APPROVED' and rows['Sales overview']['frozen'] and rows['Sales overview']['approval']['by'] == 'a@b.co'
    assert rows['Second']['status'] == 'WIP' and rows['Second']['run_as'] == 'current_user' and rows['Second']['deprecated'] is None
    for r in rows.values():
        assert not ({'datasources', 'displays', 'dashboards', 'connections', 'parameters'} & set(r))      # status and identity only
    # a member of the project sees the jobs attached to it at the level their project role maps to (AD-3), identity and status only
    assert {r['name'] for r in service.jobs_of_project(other_user, 'sales')} == {'Sales overview', 'Second'}
    assert [r['name'] for r in service.jobs_of_project(other_user, 'mine')] == ['Elsewhere']
    with pytest.raises(NotPermitted):
        service.jobs_of_project(user, 'nobody-knows')


def test_a_wrong_key_or_a_damaged_credential_is_never_taken_for_a_secret(env):
    """The product's encryption does not authenticate, so a wrong key yields random bytes; the sealed check value must catch it every time."""
    import base64
    import os
    from pgadmin.cdeadmin.bi_jobs.service import _seal, _unseal
    from pgadmin.utils.crypto import decrypt, encrypt
    service, user, _, _ = env
    assert _unseal(_seal('S3CRET')) == 'S3CRET' and _unseal(_seal('a:b:c')) == 'a:b:c' and _unseal(_seal('é€')) == 'é€'
    wrong = 0
    for n in range(400):                                            # short secrets are the ones whose garbage can decode as text
        cipher = encrypt(_seal('tok'), KEY)
        try:
            _unseal(decrypt(cipher, f'{n:04d}-a-different-key-0123456789abcdef'))
            wrong += 1
        except BIJobError:
            pass
    assert wrong == 0
    for damaged in (b'', b'sr1:', b'sr1:0000:x', b'plain-secret', bytes([255, 254, 253]), os.urandom(40)):
        with pytest.raises(BIJobError, match='could not be unlocked'):
            _unseal(damaged)
    service.crypt_key = lambda: (True, KEY)
    service.save_git_credential(user, 'git.example.com', 'u', 'tok', 'token')
    row = service.s.query(service.GitCredential).one()
    raw = base64.b64decode(row.secret if isinstance(row.secret, bytes) else str(row.secret).encode())
    row.secret = base64.b64encode(raw[:-1] + bytes([raw[-1] ^ 1]))                    # one flipped bit in the stored value
    service.s.commit()
    with pytest.raises(BIJobError, match='could not be unlocked'):
        service._credential(user, {'kind': 'https', 'host': 'git.example.com'})


def test_a_server_event_trigger_needs_a_firebird_connection_with_a_registered_database(env):
    service, user, _, _ = env
    job = ready(service, user)
    event = {'cache': {'refresh': {'triggers': [{'kind': 'event', 'event': 'ORDERS_CHANGED'}]}}}
    with pytest.raises(BIJobError, match='needs a Firebird connection'):
        service.set_datasource(user, job['job_id'], dict(DS, **event))                      # the fixture connection is PostgreSQL
    firebird = dict(CONN, engine='Firebird (embedded)')
    service.set_connections(user, job['job_id'], [firebird])
    saved = service.set_datasource(user, job['job_id'], dict(DS, **event))
    assert saved['datasources'][0]['cache']['refresh']['triggers'][0]['event'] == 'ORDERS_CHANGED'
    service.set_connections(user, job['job_id'], [dict(firebird, database_target_id=None)])
    with pytest.raises(BIJobError, match='registered database'):
        service.set_datasource(user, job['job_id'], dict(DS, name='again', **event))


def test_project_git_settings_follow_who_may_change_what(env):
    service, user, _, _ = env
    service.project_access = {'sales': 'manager', 'ops': 'editor', 'hr': 'viewer'}.get
    service.set_git_settings('application', '', {'enabled': True, 'branch': 'main'})
    # a manager sets the project scope; keys left out are inherited
    got = service.set_project_git('sales', 'project', {'branch': 'release', 'directory': 'bi'})
    assert got['project'] == {'branch': 'release', 'directory': 'bi'} and got['effective']['branch'] == 'release' and got['effective']['enabled'] is True
    assert got['can_edit_project'] and not got['can_edit_override'] and not got['can_set_repository']
    # replacing the scope without a key hands that key back to the application default
    assert service.set_project_git('sales', 'project', {'directory': 'bi'})['effective']['branch'] == 'main'
    # the repository folder, the override and a project the user may not manage are refused
    with pytest.raises(NotPermitted, match='repository folder'):
        service.set_project_git('sales', 'project', {'repository': '/srv/anywhere'})
    with pytest.raises(NotPermitted, match='project override'):
        service.set_project_git('sales', 'project_override', {'enabled': False})
    with pytest.raises(NotPermitted, match='manager access'):
        service.set_project_git('ops', 'project', {'branch': 'x'})
    with pytest.raises(NotPermitted, match='viewer access'):
        service.project_git('unknown')
    assert service.project_git('hr')['can_edit_project'] is False
    # an administrator sets the repository and the override, and the override wins
    admin = service.set_project_git('sales', 'project_override', {'branch': 'locked', 'repository': '/srv/repo'}, administrator=True)
    assert admin['effective']['branch'] == 'locked' and admin['effective']['repository'] == '/srv/repo' and admin['can_set_repository']
    for bad, msg in (('../x', 'project is not valid'), ('', 'project is not valid')):
        with pytest.raises(BIJobError, match=msg):
            service.project_git(bad)
    with pytest.raises(BIJobError, match='scope must be'):
        service.set_project_git('sales', 'application', {})
