"""BI job status workflow and datasource/cache validation (docs/ANALYTICS_JOB_MODEL.md, approved 2026-12-01)."""
import pytest

from pgadmin.cdeadmin.bi_jobs import statuses as st
from pgadmin.cdeadmin.bi_jobs.datasource import normalize_datasource, normalize_cache, reject_credentials
from pgadmin.cdeadmin.bi_jobs.errors import BIJobError


# ---- status workflow ------------------------------------------------------------------------------------------------
def test_status_names_map_to_the_four_ddn_statuses():
    assert [st.to_ddn(s) for s in st.JOB_STATUSES] == ['draft', 'in_progress', 'in_review', 'accepted']
    assert [st.from_ddn(st.to_ddn(s)) for s in st.JOB_STATUSES] == list(st.JOB_STATUSES)
    with pytest.raises(st.StatusError):
        st.to_ddn('DEPRECATED')            # deprecation is a project record, never a job status


def test_moves_follow_the_approved_lifecycle():
    assert st.move({'status': 'WIP'}, 'DRAFT') == 'DRAFT'
    assert st.move({'status': 'DRAFT'}, 'PENDING') == 'PENDING'
    assert st.move({'status': 'PENDING'}, 'DRAFT') == 'DRAFT'           # sent back from review
    assert st.move({'status': 'PENDING'}, 'APPROVED') == 'APPROVED'
    for current, target in (('WIP', 'PENDING'), ('WIP', 'APPROVED'), ('DRAFT', 'APPROVED'), ('PENDING', 'WIP')):
        with pytest.raises(st.StatusError):
            st.move({'status': current}, target)


def test_an_approved_job_is_frozen():
    for target in st.JOB_STATUSES:
        with pytest.raises(st.StatusError, match='frozen'):
            st.move({'status': 'APPROVED'}, target)


def test_policy_and_checks_gate_a_move():
    with pytest.raises(st.StatusError, match='Policy'):
        st.move({'status': 'PENDING'}, 'APPROVED', policy=st.DenyPolicy({'status:PENDING->APPROVED'}))
    failing = lambda job: [st.Check('cached datasources have a refresh rule', False)]
    with pytest.raises(st.StatusError, match='Checks failed'):
        st.move({'status': 'DRAFT'}, 'PENDING', checks=failing)
    warning = lambda job: [st.Check('filter mapped to every card', False, severity='warning')]
    assert st.move({'status': 'DRAFT'}, 'PENDING', checks=warning) == 'PENDING'


def test_a_new_revision_starts_at_wip_and_points_at_its_source():
    approved = {'status': 'APPROVED', 'job_id': 'job-1', 'revision': 1}
    new = st.new_revision(approved)
    assert new == {'status': 'WIP', 'revision': 2, 'revision_of': {'job_id': 'job-1', 'revision': 1}}
    with pytest.raises(st.StatusError):
        st.new_revision({'status': 'DRAFT', 'job_id': 'job-2'})


def test_approving_a_revision_proposes_deprecating_the_old_job():
    revision = {'status': 'APPROVED', 'job_id': 'job-2', 'revision': 2, 'revision_of': {'job_id': 'job-1', 'revision': 1}}
    proposal = st.propose_deprecation(revision)
    assert (proposal.job_id, proposal.target_kind, proposal.replacement_job_id) == ('job-1', 'replacement', 'job-2')
    assert st.propose_deprecation({'status': 'APPROVED', 'job_id': 'job-9', 'revision': 1}) is None
    assert st.propose_deprecation({**revision, 'status': 'DRAFT'}) is None
    with pytest.raises(st.StatusError):
        st.Deprecation('job-1', 1, 'replacement')                  # a replacement needs its target
    with pytest.raises(st.StatusError):
        st.Deprecation('job-1', 1, 'archive', replacement_job_id='x')
    assert st.Deprecation('job-1', 1, 'archive').target_kind == 'archive'


# ---- datasource ---------------------------------------------------------------------------------------------------
def remote(**over):
    base = {'name': 'orders', 'mode': 'cached', 'connection_ref': 'conn-1', 'object': {'kind': 'table', 'name': 'public.orders'},
            'columns': [{'name': 'order_id', 'type': 'integer', 'primary_key': True}, {'name': 'amount', 'type': 'numeric'}]}
    base.update(over)
    return base


def test_a_cached_datasource_gets_defaults():
    ds = normalize_datasource(remote())
    assert ds['mode'] == 'cached' and ds['identity'] == 'current_user' and ds['writable'] is False
    cache = ds['cache']
    assert cache['share'] == 'private' and cache['refresh']['method'] == 'replace'
    assert cache['refresh']['triggers'] == [{'kind': 'manual'}]
    assert cache['max_size']['on_limit'] == 'stop' and cache['schema_drift'] == 'stop'
    assert cache['failure'] == {'retries': 3, 'backoff_seconds': 300, 'alert_after': 3}


def test_a_live_datasource_has_no_cache_and_cannot_be_written():
    ds = normalize_datasource(remote(mode='live'))
    assert ds['cache'] is None
    with pytest.raises(BIJobError, match='local BI database only'):
        normalize_datasource(remote(mode='live', writable=True))


def test_a_local_datasource_is_cache_only_and_editable():
    ds = normalize_datasource({'name': 'region_groups', 'mode': 'local', 'writable': True,
                               'columns': [{'name': 'region', 'type': 'varchar(20)', 'primary_key': True}, {'name': 'grp'}]})
    assert ds['connection_ref'] is None and ds['object'] is None and ds['cache'] is None
    assert [a['kind'] for a in ds['write_actions']] == ['insert', 'update', 'delete']
    for bad in ({'connection_ref': 'conn-1'}, {'object': {'kind': 'table', 'name': 't'}}, {'columns': []}):
        raw = {'name': 'lookup', 'mode': 'local', 'columns': [{'name': 'a'}]}
        raw.update(bad)
        with pytest.raises(BIJobError):
            normalize_datasource(raw)
    with pytest.raises(BIJobError, match='never refreshed'):
        normalize_datasource({'name': 'l', 'mode': 'local', 'columns': [{'name': 'a'}],
                              'cache': {'refresh': {'triggers': [{'kind': 'interval', 'seconds': 60}]}}})


def test_writing_to_a_remote_backed_cache_needs_keyed_refresh():
    with pytest.raises(BIJobError, match='keyed refresh'):
        normalize_datasource(remote(writable=True))
    ds = normalize_datasource(remote(writable=True, cache={'refresh': {'method': 'keyed', 'key': ['order_id'],
                                                                       'incremental_column': 'updated_at'}}))
    assert ds['writable'] and ds['cache']['refresh']['method'] == 'keyed'
    with pytest.raises(BIJobError, match='needs the key'):
        normalize_cache({'refresh': {'method': 'keyed'}})
    with pytest.raises(BIJobError, match='belong to keyed refresh'):
        normalize_cache({'refresh': {'method': 'replace', 'key': ['a']}})


def test_update_and_delete_actions_need_a_primary_key():
    with pytest.raises(BIJobError, match='primary key'):
        normalize_datasource({'name': 'l', 'mode': 'local', 'writable': True, 'columns': [{'name': 'a'}],
                              'write': {'actions': [{'kind': 'update'}]}})


def test_refresh_triggers():
    cache = normalize_cache({'refresh': {'triggers': [
        {'kind': 'interval', 'seconds': 900}, {'kind': 'schedule', 'cron': '0 6 * * 1-5', 'time_zone': 'America/Toronto'},
        {'kind': 'event', 'event': 'ORDERS_CHANGED'}, {'kind': 'kafka', 'topic': 'orders.events'}, {'kind': 'manual'}]}})
    kinds = [t['kind'] for t in cache['refresh']['triggers']]
    assert kinds == ['interval', 'schedule', 'event', 'kafka', 'manual']
    assert cache['refresh']['triggers'][3]['available'] is False        # Kafka ingestion is a beta feature
    for bad in ({'kind': 'interval', 'seconds': 1}, {'kind': 'schedule', 'cron': 'every day'}, {'kind': 'event', 'event': 'bad name'},
                {'kind': 'kafka'}, {'kind': 'unknown'}):
        with pytest.raises(BIJobError):
            normalize_cache({'refresh': {'triggers': [bad]}})


def test_the_running_identity_is_a_choice_not_a_credential():
    assert normalize_datasource(remote())['identity'] == 'current_user'
    ds = normalize_datasource(remote(identity='as_user', account_ref='svc-reporting'))
    assert ds['account_ref'] == 'svc-reporting'
    with pytest.raises(BIJobError, match='service account'):
        normalize_datasource(remote(identity='as_user'))
    with pytest.raises(BIJobError, match='belongs to'):
        normalize_datasource(remote(account_ref='svc-reporting'))


@pytest.mark.parametrize('key', ['password', 'Secret', 'token', 'username', 'host', 'port', 'dsn', 'connection_string', 'api_key'])
def test_credentials_and_connection_details_never_enter_a_job(key):
    with pytest.raises(BIJobError, match='never holds credentials'):
        normalize_datasource(remote(**{key: 'x'}))
    with pytest.raises(BIJobError, match='never holds credentials'):
        reject_credentials({'cache': {'protect': {key: 'x'}}})


def test_bad_names_and_modes_are_reported_with_their_path():
    with pytest.raises(BIJobError) as caught:
        normalize_datasource(remote(mode='streamed'))
    assert caught.value.path == 'datasource.mode'
    with pytest.raises(BIJobError, match='letter or underscore'):
        normalize_datasource(remote(name='my orders'))
    with pytest.raises(BIJobError, match='duplicate column'):
        normalize_datasource(remote(columns=[{'name': 'a'}, {'name': 'A'}]))
    with pytest.raises(BIJobError, match='choose a connection'):
        normalize_datasource(remote(connection_ref=''))
    with pytest.raises(BIJobError, match='choose a table'):
        normalize_datasource(remote(object={'kind': 'table', 'name': ''}))
