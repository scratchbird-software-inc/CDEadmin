"""Signed embeds of a job's display or dashboard (docs/ANALYTICS_MODULE.md AN-DLV-08 to AN-DLV-10, AN-DLV-13, AD-5), on the real Firebird store.

Tokens are signed and verified by the production token code and secrets are encrypted by the production key ring; the data reader is a fake that returns
fixed rows, so these tests prove the embed rules (switch, tokens, claims, replay, rotation, live rights, result policy, escaping), not a database read.
"""
import base64
import json
import uuid
import xml.dom.minidom
from datetime import datetime, timedelta, timezone

import pytest
import test_cdeadmin_relational_providers  # noqa: F401

pytest.importorskip('sqlalchemy_firebird', reason='needs the sqlalchemy-firebird dialect (requirements.txt)')
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from pgadmin.model import BIJobEmbedKey, Role, User, db
from pgadmin.cdeadmin.config_store.baseline import create_baseline
from pgadmin.cdeadmin.config_store.firebird_dialect import config_store_url
from pgadmin.cdeadmin.config_store.seed import seed_baseline
from pgadmin.cdeadmin.bi import embed_tokens as tokens
from pgadmin.cdeadmin.bi.embeds import EmbedDenied, EmbedRateLimited
from pgadmin.cdeadmin.bi_jobs.embeds import JobEmbedService, normalize_embed
from pgadmin.cdeadmin.bi_jobs.errors import BIJobError, NotPermitted
from pgadmin.cdeadmin.bi_jobs.service import BIJobService, JobConflict, JobNotFound
from pgadmin.cdeadmin.report_scheduler.crypto import WorkerKeyRing
from test_bi_job_delivery import CONN, COLUMNS, DS, EXPORT, ROWS, Clock, make_job

ORIGIN = 'https://intranet.example.org'
KEYS = {'k1': base64.b64encode(bytes(range(32))).decode()}


def definition(**extra):
    return dict({'name': 'Public sales', 'target': {'kind': 'display', 'name': 'Orders'}, 'origins': [ORIGIN],
                 'parameters': [{'id': 'region', 'mode': 'locked'}], 'max_token_lifetime_seconds': 600}, **extra)


@pytest.fixture(scope='module')
def folder(tmp_path_factory):
    return tmp_path_factory.mktemp('bijobembeds')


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
    ring = WorkerKeyRing(KEYS, 'k1')
    embeds = JobEmbedService(s, service, service.access, ring, reader_for, clock=clock,
                             config={'enabled': True, 'allow_downloads': True, 'ip_rate': (3, 0.0001), 'embed_rate': (1000, 100.0)})
    yield embeds, service, s, ids, state, clock
    s.close()
    eng.dispose()
    import gc
    gc.collect()


def grant(service, owner, jid, user_id, level):
    service.access.access.add_grant(owner, 'job', 'bi-jobs', jid, 'user', user_id, level)


def enabled(embeds, ids, jid, **extra):
    made = embeds.create(ids['owner'], jid, definition(**extra))
    embeds.enable(ids['owner'], made['id'])
    return made


def denied(embeds, token, embed_id, **kw):
    with pytest.raises(EmbedDenied) as caught:
        embeds.authenticate(token, embed_id, **kw)
    return caught.value.code


# -- definitions and the server switch ----------------------------------------------------------------------------------------------------------
def test_an_embed_is_created_disabled_with_its_secret_shown_once_and_stored_encrypted(env):
    embeds, service, s, u, *_ = env
    jid = make_job(service, u['owner'])
    made = embeds.create(u['owner'], jid, definition())
    assert made['status'] == 'disabled' and made['disabled_reason'] == 'new' and made['definition']['display']['download'] is False
    secret = made['new_key']['secret']
    assert made['new_key']['algorithm'] == 'HS256' and made['keys'].keys() == {'current'}
    again = embeds.get(u['owner'], made['id'])
    assert 'new_key' not in again and secret not in json.dumps(again)                  # never shown again
    stored = s.query(BIJobEmbedKey).filter_by(embed_id=made['id']).one()
    assert secret not in stored.encrypted_value and json.loads(stored.encrypted_value)['key_id'] == 'k1'
    assert made['frame_ancestors'] == ORIGIN


def test_nothing_is_available_until_the_administrator_switches_embeds_on_and_a_key_ring_exists(env):
    embeds, service, s, u, *_ = env
    jid = make_job(service, u['owner'])
    embeds.config['enabled'] = False
    assert embeds.catalog()['available'] is False and 'Ask your administrator' in embeds.catalog()['reason'] and 'CDEADMIN_BI_EMBED_ENABLED' in embeds.catalog()['admin_setting']
    with pytest.raises(BIJobError, match='not available'):
        embeds.create(u['owner'], jid, definition())
    embeds.config['enabled'] = True
    embeds.key_ring = WorkerKeyRing({}, None)
    assert embeds.available is False


@pytest.mark.parametrize('raw,match', [
    (definition(origins=['*']), 'exact origins'),
    (definition(origins=['https://a.example/path']), 'exact origins'),
    (definition(parameters=[{'id': 'region', 'mode': 'off'}]), 'locked, editable'),          # `off` is not a mode: a parameter not declared is simply not exposed
    (definition(claims=[{'name': 'embed_id'}]), 'reserved'),
    (definition(max_token_lifetime_seconds=99999), 'max_token_lifetime'),
    (definition(target={'kind': 'display', 'name': 'Nope'}), 'display not found'),
    (definition(target={'kind': 'dashboard', 'name': 'Nope'}), 'dashboard not found'),
    (definition(target={'kind': 'report', 'name': 'x'}), 'display or a dashboard'),
])
def test_a_bad_embed_definition_is_refused(env, raw, match):
    embeds, service, s, u, *_ = env
    jid = make_job(service, u['owner'])
    with pytest.raises(BIJobError, match=match):
        embeds.create(u['owner'], jid, raw)


def test_downloads_need_the_server_setting_and_names_are_unique_per_job(env):
    embeds, service, s, u, *_ = env
    jid = make_job(service, u['owner'])
    embeds.config['allow_downloads'] = False
    with pytest.raises(BIJobError, match='ALLOW_DOWNLOADS'):
        embeds.create(u['owner'], jid, definition(display={'download': True}))
    embeds.create(u['owner'], jid, definition())
    with pytest.raises(JobConflict, match='already exists'):
        embeds.create(u['owner'], jid, definition())


# -- the reviewed switch ----------------------------------------------------------------------------------------------------------------------------
def test_only_a_person_with_manage_access_enables_an_embed_and_it_needs_an_origin(env):
    embeds, service, s, u, *_ = env
    jid = make_job(service, u['owner'])
    grant(service, u['owner'], jid, u['ann'], 'edit')
    made = embeds.create(u['ann'], jid, definition())
    with pytest.raises(NotPermitted, match='agent'):
        embeds.enable(u['owner'], made['id'], actor_kind='agent')
    with pytest.raises(NotPermitted, match='manage'):
        embeds.enable(u['ann'], made['id'])
    with pytest.raises(JobNotFound):
        embeds.enable(u['cy'], made['id'])
    bare = embeds.create(u['owner'], jid, definition(name='No origin', origins=[]))
    with pytest.raises(BIJobError, match='at least one allowed origin'):
        embeds.enable(u['owner'], bare['id'])
    assert embeds.enable(u['owner'], made['id'])['status'] == 'enabled'
    assert embeds.disable(u['owner'], made['id'])['status'] == 'disabled'


def test_changing_what_is_exposed_switches_the_embed_off_again_but_a_rename_does_not(env):
    embeds, service, s, u, *_ = env
    jid = make_job(service, u['owner'])
    made = enabled(embeds, u, jid)
    renamed = embeds.update(u['owner'], made['id'], 1, definition(name='Renamed'))
    assert renamed['status'] == 'enabled' and renamed['revision'] == 2
    moved = embeds.update(u['owner'], made['id'], 2, definition(name='Renamed', origins=[ORIGIN, 'https://other.example.org']))
    assert moved['status'] == 'disabled' and moved['disabled_reason'] == 'changed'
    with pytest.raises(JobConflict):
        embeds.update(u['owner'], made['id'], 1, definition())


# -- tokens ------------------------------------------------------------------------------------------------------------------------------------------
def test_a_minted_token_verifies_and_carries_only_what_the_embed_declares(env):
    embeds, service, s, u, state, clock = env
    jid = make_job(service, u['owner'])
    made = enabled(embeds, u, jid)
    minted = embeds.mint(u['owner'], made['id'], params={'region': 'EMEA'}, ttl_seconds=300)
    session = embeds.authenticate(minted['token'], made['id'])
    assert session.params == {'region': 'EMEA'} and session.owner_id == u['owner']
    with pytest.raises(BIJobError, match='refused'):
        embeds.mint(u['owner'], made['id'], params={'secret_column': 'x'})                 # an undeclared parameter is never issued
    with pytest.raises(BIJobError, match='lifetime cap'):
        embeds.mint(u['owner'], made['id'], ttl_seconds=601)


def test_forged_tampered_expired_unknown_and_disabled_tokens_are_all_refused(env):
    embeds, service, s, u, state, clock = env
    jid = make_job(service, u['owner'])
    made = enabled(embeds, u, jid)
    other = enabled(embeds, u, jid, name='Other')
    token = embeds.mint(u['owner'], made['id'], ttl_seconds=60)['token']
    assert denied(embeds, token, other['id']) in ('signature', 'aud_mismatch', 'audience')          # a token of one embed is no token of another
    forged = tokens.sign('x' * 43, 'kdeadbeef', {'aud': made['id'], 'iat': int(clock().timestamp()), 'exp': int(clock().timestamp()) + 60})
    assert denied(embeds, forged, made['id']) == 'signature'
    head, body, sig = token.split('.')
    assert denied(embeds, f'{head}.{body[:-2]}xx.{sig}', made['id']) in ('signature', 'malformed')
    assert denied(embeds, 'junk', made['id']) == 'malformed'
    assert denied(embeds, token, str(uuid.uuid4())) == 'unknown_embed'
    clock.advance(minutes=5)
    assert denied(embeds, token, made['id']) in ('expired', 'exp', 'token_expired')
    fresh = embeds.mint(u['owner'], made['id'], ttl_seconds=60)['token']
    embeds.disable(u['owner'], made['id'])
    assert denied(embeds, fresh, made['id']) == 'disabled'


def test_a_one_time_token_opens_once_and_a_replay_or_a_token_never_opened_is_refused(env):
    embeds, service, s, u, state, clock = env
    jid = make_job(service, u['owner'])
    made = enabled(embeds, u, jid, require_jti=True)
    token = embeds.mint(u['owner'], made['id'])['token']
    assert denied(embeds, token, made['id'], use='continue') == 'not_opened'              # nothing runs before the opening call
    embeds.authenticate(token, made['id'], use='open')
    embeds.authenticate(token, made['id'], use='consume')
    assert denied(embeds, token, made['id'], use='consume') == 'replay'
    assert denied(embeds, token, made['id'], use='open') == 'replay'
    embeds.authenticate(token, made['id'], use='continue')


def test_key_rotation_keeps_the_old_key_for_tokens_in_flight_until_it_is_retired_and_revoking_kills_every_token(env):
    embeds, service, s, u, state, clock = env
    jid = make_job(service, u['owner'])
    made = enabled(embeds, u, jid)
    old = embeds.mint(u['owner'], made['id'])['token']
    rotated = embeds.rotate(u['owner'], made['id'])
    assert rotated['keys'].keys() == {'current', 'previous'} and rotated['new_key']['secret'] and rotated['keys']['current']['kid'] != rotated['keys']['previous']['kid']
    embeds.authenticate(old, made['id'])                                                   # still accepted: it was signed with the previous key
    new = embeds.mint(u['owner'], made['id'])['token']
    embeds.retire_previous_key(u['owner'], made['id'])
    assert denied(embeds, old, made['id']) == 'signature'
    embeds.authenticate(new, made['id'])
    revoked = embeds.revoke(u['owner'], made['id'])
    assert revoked['status'] == 'revoked' and revoked['keys'] == {}
    assert denied(embeds, new, made['id']) in ('signature', 'disabled')
    with pytest.raises(BIJobError, match='revoked'):
        embeds.enable(u['owner'], made['id'])
    with pytest.raises(BIJobError, match='revoked'):
        embeds.mint(u['owner'], made['id'])


def test_a_key_that_cannot_be_decrypted_verifies_nothing(env):
    embeds, service, s, u, *_ = env
    jid = make_job(service, u['owner'])
    made = enabled(embeds, u, jid)
    token = embeds.mint(u['owner'], made['id'])['token']
    embeds.key_ring = WorkerKeyRing({'k2': base64.b64encode(bytes(range(1, 33))).decode()}, 'k2')       # the ring lost the key the secrets were made under
    assert denied(embeds, token, made['id']) == 'signature'


def test_the_ip_rate_limit_answers_with_a_wait(env):
    embeds, *_ = env
    for _ in range(3):
        embeds.admit_ip('203.0.113.9')
    with pytest.raises(EmbedRateLimited) as limited:
        embeds.admit_ip('203.0.113.9')
    assert limited.value.retry_after >= 1
    embeds.admit_ip('203.0.113.10')                                                            # another address has its own budget


# -- the owner's live rights ---------------------------------------------------------------------------------------------------------------------
def test_an_embed_turns_itself_off_when_its_owner_loses_manage_access_or_its_target_is_removed(env):
    embeds, service, s, u, state, clock = env
    jid = make_job(service, u['owner'])
    grant(service, u['owner'], jid, u['ann'], 'manage')
    made = embeds.create(u['ann'], jid, definition())
    embeds.enable(u['owner'], made['id'])
    token = embeds.mint(u['ann'], made['id'])['token']
    embeds.authenticate(token, made['id'])
    from pgadmin.model import BIJobGrant
    s.query(BIJobGrant).filter_by(resource_id=jid, principal_user_id=u['ann']).delete()
    s.commit()
    assert denied(embeds, token, made['id']) == 'owner_lost_access'
    now = embeds.get(u['owner'], made['id'])
    assert now['status'] == 'disabled' and now['disabled_reason'] == 'owner_lost_access'
    second = enabled(embeds, u, jid, name='Second')
    token2 = embeds.mint(u['owner'], second['id'])['token']
    service.remove_display(u['owner'], jid, 'Orders')
    assert denied(embeds, token2, second['id']) == 'target_missing'
    assert embeds.get(u['owner'], second['id'])['disabled_reason'] == 'target_missing'


# -- what a verified session sees ------------------------------------------------------------------------------------------------------------------------
def svg_of(view):
    doc = xml.dom.minidom.parseString(view['svg'])                 # a well-formed document: nothing from the data can break out of it
    assert doc.documentElement.tagName == 'svg'
    return view['svg']


def test_the_picture_is_drawn_on_the_host_as_the_owner_without_the_hidden_column_and_with_the_data_escaped(env):
    embeds, service, s, u, state, clock = env
    jid = make_job(service, u['owner'])
    state['rows'] = [[1, 60, 'A&B<i>', 'topsecret'], [2, 70, 'APAC', 'topsecret']]
    service.set_display(u['owner'], jid, {'name': 'Orders', 'chart_type': 'bar', 'datasources': ['orders'], 'mapping': {'x': 'region', 'y': 'amount'}, 'result_policy': EXPORT})
    made = enabled(embeds, u, jid, parameters=[])
    session = embeds.authenticate(embeds.mint(u['owner'], made['id'])['token'], made['id'])
    view = embeds.view(session)
    svg = svg_of(view)
    assert view['title'] == 'Orders' and view['rows'] == 2
    assert 'topsecret' not in svg                                           # the hidden column is not in the picture
    assert 'A&amp;B&lt;i&gt;' in svg and 'A&B<i>' not in svg                  # the data is escaped, never markup
    assert state['seen'][-1] == u['owner'] and svg.count('<rect') >= 3
    assert '<script' not in svg and 'href' not in svg and 'http' not in svg.replace('http://www.w3.org/2000/svg', '')   # no script, link or external reference


def test_locked_parameters_filter_the_rows_and_a_viewer_can_change_only_what_is_editable(env):
    embeds, service, s, u, state, clock = env
    jid = make_job(service, u['owner'])
    state['rows'] = [[1, 60, 'EMEA', 's'], [2, 70, 'APAC', 's'], [3, 80, 'EMEA', 's']]
    service.set_display(u['owner'], jid, {'name': 'Orders', 'chart_type': 'table', 'datasources': ['orders']})
    made = enabled(embeds, u, jid, parameters=[{'id': 'region', 'mode': 'locked'}, {'id': 'order_id', 'mode': 'editable'}])
    session = embeds.authenticate(embeds.mint(u['owner'], made['id'], params={'region': 'EMEA'})['token'], made['id'])
    assert embeds.view(session)['rows'] == 2
    assert embeds.view(session, {'region': 'APAC'})['rows'] == 2                         # a locked parameter cannot be overridden by the viewer
    assert embeds.view(session, {'order_id': 3})['rows'] == 1                            # an editable one can
    assert embeds.view(session, {'amount': 70})['rows'] == 2                             # an undeclared column is ignored, not an escape hatch


def test_a_dashboard_is_composed_from_its_cards_and_a_failing_read_is_counted_not_revealed(env):
    embeds, service, s, u, state, clock = env
    jid = make_job(service, u['owner'])
    service.set_display(u['owner'], jid, {'name': 'ByRegion', 'chart_type': 'bar', 'datasources': ['orders'], 'mapping': {'x': 'region', 'y': 'amount'}})
    service.set_dashboard(u['owner'], jid, {'name': 'Board', 'cards': [
        {'id': 'a', 'kind': 'display', 'display': 'Orders', 'x': 0, 'y': 0, 'w': 12, 'h': 6},
        {'id': 'b', 'kind': 'display', 'display': 'ByRegion', 'x': 12, 'y': 0, 'w': 12, 'h': 6},
        {'id': 't', 'kind': 'text', 'text': '# Notes & more', 'x': 0, 'y': 6, 'w': 24, 'h': 3}]})
    made = enabled(embeds, u, jid, target={'kind': 'dashboard', 'name': 'Board'}, parameters=[])
    session = embeds.authenticate(embeds.mint(u['owner'], made['id'])['token'], made['id'])
    view = embeds.view(session)
    svg = svg_of(view)
    assert view['title'] == 'Board' and svg.count('<svg') == 1 and 'Notes &amp; more' in svg and 'ByRegion' in svg
    state['error'] = RuntimeError('db password is hunter2')
    with pytest.raises(EmbedDenied) as failed:
        embeds.view(session)
    assert failed.value.code == 'run_failed' and 'hunter2' not in str(failed.value)
    stats = embeds.stats(u['owner'], made['id'])
    assert stats[0]['views'] == 1 and stats[0]['errors'] == 1


def test_a_download_needs_the_server_setting_the_embed_switch_and_the_display_policy_and_hides_the_redacted_column(env):
    embeds, service, s, u, state, clock = env
    jid = make_job(service, u['owner'])
    made = enabled(embeds, u, jid, parameters=[], display={'download': True})
    session = embeds.authenticate(embeds.mint(u['owner'], made['id'])['token'], made['id'])
    out = embeds.export(session, 'csv')
    text = base64.b64decode(out['content_b64']).decode()
    assert text.splitlines()[0] == 'order_id,amount,region' and 's1' not in text
    with pytest.raises(EmbedDenied):
        embeds.export(session, 'xlsx')                                                    # the display's policy allows csv and json only
    embeds.config['allow_downloads'] = False
    with pytest.raises(EmbedDenied):
        embeds.export(session, 'csv')                                                     # the server setting is off
    embeds.config['allow_downloads'] = True
    plain = enabled(embeds, u, jid, name='No downloads', parameters=[])
    with pytest.raises(EmbedDenied):
        embeds.export(embeds.authenticate(embeds.mint(u['owner'], plain['id'])['token'], plain['id']), 'csv')    # the embed's own switch is off


def test_a_viewer_of_the_job_sees_no_embeds_and_an_editor_sees_them(env):
    embeds, service, s, u, *_ = env
    jid = make_job(service, u['owner'])
    grant(service, u['owner'], jid, u['ann'], 'view')
    grant(service, u['owner'], jid, u['bob'], 'edit')
    made = embeds.create(u['owner'], jid, definition())
    assert embeds.list(u['ann'], jid) == [] and embeds.list(u['bob'], jid)[0]['id'] == made['id']
    with pytest.raises(JobNotFound):
        embeds.get(u['ann'], made['id'])
    with pytest.raises(JobNotFound):
        embeds.list(u['cy'], jid)
    assert normalize_embed(definition(), service.get(u['owner'], jid), embeds.caps)['target']['name'] == 'Orders'
