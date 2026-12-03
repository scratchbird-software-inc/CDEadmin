"""Publication of a job's dashboard to the dashboard server and its devices (docs/ANALYTICS_MODULE.md AN-DASH-10, AN-DLV-12, AN-DLV-13), on the real Firebird store.

The data reader is a fake that returns fixed rows, so these tests prove the rules (switch, identity, hashed tokens, narrowing, live rights), not a database read.
"""
import json
import uuid
from datetime import datetime, timedelta

import pytest
import test_cdeadmin_relational_providers  # noqa: F401

pytest.importorskip('sqlalchemy_firebird', reason='needs the sqlalchemy-firebird dialect (requirements.txt)')
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from pgadmin.model import BIJobDevice, BIJobGrant, Role, User, db
from pgadmin.cdeadmin.config_store.baseline import create_baseline
from pgadmin.cdeadmin.config_store.firebird_dialect import config_store_url
from pgadmin.cdeadmin.config_store.seed import seed_baseline
from pgadmin.cdeadmin.bi.embeds import EmbedDenied, EmbedRateLimited
from pgadmin.cdeadmin.bi_jobs.errors import BIJobError, NotPermitted
from pgadmin.cdeadmin.bi_jobs.publications import JobPublicationService, hash_token, normalize_publication
from pgadmin.cdeadmin.bi_jobs.service import BIJobService, JobConflict, JobNotFound
from test_bi_job_delivery import COLUMNS, EXPORT, ROWS, Clock, make_job


def spec(**extra):
    return dict({'name': 'Lobby', 'dashboard': 'Board', 'refresh_seconds': 30}, **extra)


@pytest.fixture(scope='module')
def folder(tmp_path_factory):
    return tmp_path_factory.mktemp('bijobpublications')


@pytest.fixture()
def env(folder):
    eng = create_engine(config_store_url(folder / f'cfg-{uuid.uuid4().hex[:8]}.fdb'))
    create_baseline(eng, db.metadata)
    s = Session(eng)
    seed_baseline(s, schema_version=69, email='a@b.co', password_hash='x')
    s.commit()
    team = Role(name='team', description='')
    s.add(team)
    users = {}
    for name in ('owner', 'ann', 'bob', 'cy'):
        u = User(email=f'{name}@x.co', username=name, password='x', active=True, auth_source=f'src-{name}')
        s.add(u)
        users[name] = u
    s.commit()
    for u in users.values():
        u.roles.append(team)
    s.commit()
    ids = {k: v.id for k, v in users.items()}
    service = BIJobService(s)
    state = {'rows': [list(r) for r in ROWS], 'error': None, 'seen': []}

    def reader_for(user_id):
        def read_rows(job, ds, limit):
            state['seen'].append(user_id)
            if state['error']:
                raise state['error']
            return {'columns': list(COLUMNS), 'rows': [list(r) for r in state['rows']], 'stale': False, 'state': 'fresh'}
        return read_rows
    clock = Clock()
    pubs = JobPublicationService(s, service, service.access, reader_for, clock=clock, config={'enabled': True, 'device_rate': (3, 0.0001), 'max_devices': 3})
    yield pubs, service, s, ids, state, clock
    s.close()
    eng.dispose()
    import gc
    gc.collect()


def job_with_board(service, owner):
    jid = make_job(service, owner)
    service.set_display(owner, jid, {'name': 'ByRegion', 'chart_type': 'bar', 'datasources': ['orders'], 'mapping': {'x': 'region', 'y': 'amount'}, 'result_policy': EXPORT})
    service.set_dashboard(owner, jid, {'name': 'Board', 'cards': [{'id': 'a', 'kind': 'display', 'display': 'ByRegion', 'x': 0, 'y': 0, 'w': 24, 'h': 8}]})
    return jid


def grant(service, owner, jid, user_id, level):
    service.access.access.add_grant(owner, 'job', 'bi-jobs', jid, 'user', user_id, level)


def live(pubs, u, jid, **extra):
    made = pubs.create(u['owner'], jid, spec(**extra))
    pubs.enable(u['owner'], made['id'])
    return made


def denied(pubs, token, pub_id):
    with pytest.raises(EmbedDenied) as caught:
        pubs.authenticate(token, pub_id)
    return caught.value.code


# -- definitions, the identity and the server switch ----------------------------------------------------------------------------------------------------
def test_a_publication_is_created_disabled_and_runs_as_the_person_who_published_it(env):
    pubs, service, s, u, *_ = env
    jid = job_with_board(service, u['owner'])
    grant(service, u['owner'], jid, u['ann'], 'edit')
    made = pubs.create(u['ann'], jid, spec())
    assert made['status'] == 'disabled' and made['disabled_reason'] == 'new' and made['publisher_id'] == u['ann'] and made['page'].endswith(made['id'])
    assert made['definition'] == {'name': 'Lobby', 'dashboard': 'Board', 'refresh_seconds': 30, 'theme': 'auto', 'show_title': True, 'border': True, 'fixed_filters': {}}


@pytest.mark.parametrize('raw,match', [
    (spec(identity='service-account:etl'), 'service account is beta'),
    (spec(identity=u'someone-else'), 'nobody can publish as another person'),
    (spec(dashboard='Nope'), 'dashboard not found'),
    (spec(refresh_seconds=5), '10 to 3600'),
    (spec(theme='neon'), 'theme'),
    (spec(name=' '), 'needs a name'),
    (spec(fixed_filters={'a': {'x': 1}}), 'column and a value'),
])
def test_a_bad_publication_is_refused(env, raw, match):
    pubs, service, s, u, *_ = env
    jid = job_with_board(service, u['owner'])
    with pytest.raises(BIJobError, match=match):
        pubs.create(u['owner'], jid, raw)


def test_nothing_is_available_until_the_administrator_switches_the_dashboard_server_on(env):
    pubs, service, s, u, *_ = env
    jid = job_with_board(service, u['owner'])
    pubs.config['enabled'] = False
    assert pubs.catalog()['available'] is False and 'Ask your administrator' in pubs.catalog()['reason'] and pubs.catalog()['admin_setting'] == 'CDEADMIN_BI_DASHBOARD_SERVER_ENABLED'
    with pytest.raises(BIJobError, match='not available'):
        pubs.create(u['owner'], jid, spec())


def test_names_are_unique_per_job_and_creating_needs_edit_access(env):
    pubs, service, s, u, *_ = env
    jid = job_with_board(service, u['owner'])
    pubs.create(u['owner'], jid, spec())
    with pytest.raises(JobConflict, match='already exists'):
        pubs.create(u['owner'], jid, spec(name='lobby'))
    with pytest.raises(JobNotFound):
        pubs.create(u['cy'], jid, spec(name='X'))
    grant(service, u['owner'], jid, u['ann'], 'view')
    with pytest.raises(NotPermitted):
        pubs.create(u['ann'], jid, spec(name='Y'))


# -- the reviewed switch -------------------------------------------------------------------------------------------------------------------------------
def test_only_a_person_with_manage_access_enables_a_publication_and_an_agent_never_can(env):
    pubs, service, s, u, *_ = env
    jid = job_with_board(service, u['owner'])
    grant(service, u['owner'], jid, u['ann'], 'edit')
    made = pubs.create(u['owner'], jid, spec())
    with pytest.raises(NotPermitted, match='agent'):
        pubs.enable(u['owner'], made['id'], actor_kind='agent')
    with pytest.raises(NotPermitted, match='manage'):
        pubs.enable(u['ann'], made['id'])
    with pytest.raises(JobNotFound):
        pubs.enable(u['cy'], made['id'])
    assert pubs.get(u['owner'], made['id'])['status'] == 'disabled'
    assert pubs.enable(u['owner'], made['id'])['status'] == 'enabled'
    assert pubs.disable(u['owner'], made['id'])['status'] == 'disabled'


def test_a_publisher_who_no_longer_manages_the_job_cannot_be_enabled_and_changing_what_is_shown_switches_it_off(env):
    pubs, service, s, u, *_ = env
    jid = job_with_board(service, u['owner'])
    grant(service, u['owner'], jid, u['ann'], 'edit')
    made = pubs.create(u['ann'], jid, spec(name='Edited by an editor'))
    with pytest.raises(BIJobError, match='does not manage the job'):
        pubs.enable(u['owner'], made['id'])                                         # the identity it runs as must manage the job: publish it again as that person
    mine = live(pubs, u, jid)
    renamed = pubs.update(u['owner'], mine['id'], 1, spec(name='Lobby 2', refresh_seconds=120))
    assert renamed['status'] == 'enabled' and renamed['revision'] == 2
    moved = pubs.update(u['owner'], mine['id'], 2, spec(name='Lobby 2', fixed_filters={'region': 'EMEA'}))
    assert moved['status'] == 'disabled' and moved['disabled_reason'] == 'changed'
    with pytest.raises(JobConflict):
        pubs.update(u['owner'], mine['id'], 1, spec())


# -- devices ---------------------------------------------------------------------------------------------------------------------------------------------
def test_a_device_token_is_shown_once_and_only_its_hash_is_kept(env):
    pubs, service, s, u, *_ = env
    jid = job_with_board(service, u['owner'])
    made = live(pubs, u, jid)
    device = pubs.mint_device(u['owner'], made['id'], 'Lobby screen', 30, {'region': 'EMEA'})
    token = device.pop('token')
    assert token.startswith('srdt_') and len(token) > 40 and device['token_prefix'] == token[:9] and device['state'] == 'active'
    row = s.query(BIJobDevice).one()
    assert row.token_hash == hash_token(token) and token not in json.dumps({c.name: str(getattr(row, c.name)) for c in row.__table__.columns})
    fleet = pubs.get(u['owner'], made['id'])['fleet']
    assert token not in json.dumps(fleet) and fleet[0]['token_prefix'] == token[:9] and fleet[0]['filters'] == {'region': 'EMEA'}


@pytest.mark.parametrize('label,days,filters,match', [
    ('', 30, None, 'needs a label'),
    ('x' * 129, 30, None, 'needs a label'),
    ('Screen', 0, None, '1 to 365'),
    ('Screen', 400, None, '1 to 365'),
    ('Screen', True, None, '1 to 365'),
    ('Screen', 30, {'region': 'EMEA'}, 'already fixes region'),        # the publication fixes region: a device can only add filters
])
def test_a_bad_device_is_refused_and_a_device_cannot_change_what_the_publication_fixes(env, label, days, filters, match):
    pubs, service, s, u, *_ = env
    jid = job_with_board(service, u['owner'])
    made = live(pubs, u, jid, fixed_filters={'region': 'APAC'})
    with pytest.raises(BIJobError, match=match):
        pubs.mint_device(u['owner'], made['id'], label, days, filters)


def test_minting_and_revoking_need_manage_access_and_listing_needs_edit(env):
    pubs, service, s, u, *_ = env
    jid = job_with_board(service, u['owner'])
    grant(service, u['owner'], jid, u['ann'], 'edit')
    grant(service, u['owner'], jid, u['bob'], 'view')
    made = live(pubs, u, jid)
    device = pubs.mint_device(u['owner'], made['id'], 'A', 5)
    with pytest.raises(NotPermitted, match='manage'):
        pubs.mint_device(u['ann'], made['id'], 'B', 5)
    with pytest.raises(NotPermitted, match='manage'):
        pubs.revoke_device(u['ann'], made['id'], device['id'])
    assert pubs.get(u['ann'], made['id'])['fleet'][0]['label'] == 'A'
    with pytest.raises(JobNotFound):
        pubs.get(u['bob'], made['id'])
    with pytest.raises(JobNotFound):
        pubs.mint_device(u['cy'], made['id'], 'C', 5)
    assert pubs.list(u['bob'], jid) == []


def test_a_device_token_authenticates_until_it_is_revoked_expired_or_the_publication_is_off(env):
    pubs, service, s, u, state, clock = env
    jid = job_with_board(service, u['owner'])
    made = live(pubs, u, jid)
    other = live(pubs, u, jid, name='Other')
    one = pubs.mint_device(u['owner'], made['id'], 'One', 1)
    token = one.pop('token')
    assert pubs.authenticate(token, made['id']).device.label == 'One'
    assert denied(pubs, token, other['id']) == 'unknown_device'                      # a token of one publication is no token of another
    assert denied(pubs, 'srdt_' + 'x' * 43, made['id']) == 'unknown_device'
    assert denied(pubs, '', made['id']) == 'unknown_device'
    assert denied(pubs, 'é' * 10, made['id']) == 'unknown_device'
    pubs.disable(u['owner'], made['id'])
    assert denied(pubs, token, made['id']) == 'disabled'
    pubs.enable(u['owner'], made['id'])
    clock.advance(days=2)
    assert denied(pubs, token, made['id']) == 'expired'
    fresh = pubs.mint_device(u['owner'], made['id'], 'Two', 5)['token']
    assert pubs.authenticate(fresh, made['id'])
    pubs.revoke_device(u['owner'], made['id'], pubs.get(u['owner'], made['id'])['fleet'][-1]['id'])
    assert denied(pubs, fresh, made['id']) in ('revoked', 'expired')


def test_a_revoked_device_is_refused_at_once_and_the_fleet_shows_every_state(env):
    pubs, service, s, u, state, clock = env
    jid = job_with_board(service, u['owner'])
    made = live(pubs, u, jid)
    a = pubs.mint_device(u['owner'], made['id'], 'A', 10)
    b = pubs.mint_device(u['owner'], made['id'], 'B', 1)
    pubs.revoke_device(u['owner'], made['id'], a['id'])
    assert denied(pubs, a['token'], made['id']) == 'revoked'
    clock.advance(days=2)
    states = {d['label']: d['state'] for d in pubs.get(u['owner'], made['id'])['fleet']}
    assert states == {'A': 'revoked', 'B': 'expired'}
    assert pubs.get(u['owner'], made['id'])['devices'] == 0


def test_at_most_the_configured_number_of_devices_and_a_rate_limit_after_a_valid_token(env):
    pubs, service, s, u, *_ = env
    jid = job_with_board(service, u['owner'])
    made = live(pubs, u, jid)
    tokens = [pubs.mint_device(u['owner'], made['id'], f'D{i}', 5)['token'] for i in range(3)]
    with pytest.raises(BIJobError, match='at most 3 devices'):
        pubs.mint_device(u['owner'], made['id'], 'D4', 5)
    for _ in range(3):
        pubs.authenticate(tokens[0], made['id'])
    with pytest.raises(EmbedRateLimited) as limited:
        pubs.authenticate(tokens[0], made['id'])
    assert limited.value.retry_after >= 1
    pubs.authenticate(tokens[1], made['id'])                                         # another device has its own budget
    for _ in range(3):
        pubs.admit_ip('198.51.100.1')
    pubs.config['ip_rate'] = (1, 0.0001)


# -- the live rights of the publisher ----------------------------------------------------------------------------------------------------------------------
def test_a_publication_turns_itself_off_when_its_publisher_loses_manage_access_or_the_dashboard_is_removed(env):
    pubs, service, s, u, state, clock = env
    jid = job_with_board(service, u['owner'])
    grant(service, u['owner'], jid, u['ann'], 'manage')
    made = pubs.create(u['ann'], jid, spec())
    pubs.enable(u['owner'], made['id'])
    token = pubs.mint_device(u['owner'], made['id'], 'A', 5)['token']
    pubs.authenticate(token, made['id'])
    s.query(BIJobGrant).filter_by(resource_id=jid, principal_user_id=u['ann']).delete()
    s.commit()
    assert denied(pubs, token, made['id']) == 'publisher_lost_access'
    assert pubs.get(u['owner'], made['id'])['disabled_reason'] == 'publisher_lost_access'
    second = live(pubs, u, jid, name='Second')
    token2 = pubs.mint_device(u['owner'], second['id'], 'B', 5)['token']
    service.remove_dashboard(u['owner'], jid, 'Board')
    assert denied(pubs, token2, second['id']) == 'dashboard_missing'
    assert pubs.get(u['owner'], second['id'])['disabled_reason'] == 'dashboard_missing'


# -- what a device sees ----------------------------------------------------------------------------------------------------------------------------------------
def test_a_device_sees_a_picture_drawn_as_the_publisher_without_the_hidden_column_and_it_is_counted(env):
    pubs, service, s, u, state, clock = env
    jid = job_with_board(service, u['owner'])
    state['rows'] = [[1, 60, 'EMEA', 'topsecret'], [2, 70, 'APAC', 'topsecret']]
    made = live(pubs, u, jid)
    token = pubs.mint_device(u['owner'], made['id'], 'A', 5)['token']
    session = pubs.authenticate(token, made['id'])
    out = pubs.view(session)
    assert set(out) == {'svg', 'title', 'stale', 'refresh'} and out['refresh'] == 30 and out['title'] == 'Board' and out['svg'].startswith('<svg')
    assert 'topsecret' not in out['svg'] and state['seen'][-1] == u['owner']
    device = pubs.get(u['owner'], made['id'])['fleet'][0]
    assert device['views'] == 1 and device['last_seen_at'] is not None


def test_a_device_can_only_narrow_what_the_publication_shows(env):
    pubs, service, s, u, state, clock = env
    jid = job_with_board(service, u['owner'])
    made = live(pubs, u, jid, fixed_filters={'region': 'EMEA'})
    narrow = pubs.authenticate(pubs.mint_device(u['owner'], made['id'], 'N', 5, {'order_id': 1})['token'], made['id'])
    assert pubs.effective_filters(narrow) == {'order_id': 1, 'region': 'EMEA'}
    # the publication later fixes a column that the device had fixed: the publication's value wins, the device cannot widen it
    pubs.disable(u['owner'], made['id'])
    pubs.update(u['owner'], made['id'], 1, spec(fixed_filters={'region': 'EMEA', 'order_id': 2}))
    pubs.enable(u['owner'], made['id'])
    again = pubs.authenticate(pubs.mint_device(u['owner'], made['id'], 'M', 5)['token'], made['id'])
    wide = narrow.device
    again.filters = json.loads(wide.filters)
    assert pubs.effective_filters(again) == {'order_id': 2, 'region': 'EMEA'}


def test_a_failing_read_is_a_uniform_refusal_that_reveals_nothing(env):
    pubs, service, s, u, state, clock = env
    jid = job_with_board(service, u['owner'])
    made = live(pubs, u, jid)
    session = pubs.authenticate(pubs.mint_device(u['owner'], made['id'], 'A', 5)['token'], made['id'])
    state['error'] = RuntimeError('db password is hunter2')
    with pytest.raises(EmbedDenied) as failed:
        pubs.view(session)
    assert failed.value.code == 'run_failed' and 'hunter2' not in str(failed.value)


def test_normalize_publication_applies_the_defaults(env):
    pubs, service, s, u, *_ = env
    jid = job_with_board(service, u['owner'])
    out = normalize_publication({'name': 'N', 'dashboard': 'Board'}, service.get(u['owner'], jid))
    assert out == {'name': 'N', 'dashboard': 'Board', 'refresh_seconds': 60, 'theme': 'auto', 'show_title': True, 'border': True, 'fixed_filters': {}}
