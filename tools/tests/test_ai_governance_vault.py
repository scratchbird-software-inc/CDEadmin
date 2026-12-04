##########################################################################
# CDEadmin AI governance, step 4b (first part): credentials and the log key in the encrypted store, grants for runs that
# continue while locked, and the sealed event log.
##########################################################################

from __future__ import annotations

import sys
import types
from pathlib import Path
from types import ModuleType

import pytest

ROOT = Path(__file__).resolve().parents[2]
WEB = ROOT / 'web'
if str(WEB) not in sys.path:
    sys.path.insert(0, str(WEB))
if 'pgadmin' not in sys.modules:
    package = ModuleType('pgadmin')
    package.__path__ = [str(WEB / 'pgadmin')]
    sys.modules['pgadmin'] = package

from pgadmin.cdeadmin.ai_governance import (  # noqa: E402
    AIVault, ApprovalService, CredentialError, EventStore, KeyGrants, parse_reference,
)
from pgadmin.cdeadmin.ai_governance.common import GovernanceError  # noqa: E402
from pgadmin.cdeadmin.ai_governance.events import (  # noqa: E402
    EventLocked, is_sealed, seal, unseal,
)
from pgadmin.cdeadmin.user_config_db import UserConfigLockedError, UserConfigurationDatabase  # noqa: E402

REF = 'cde-secret://ai/model-key'
SECRET = b'sk-live-DO-NOT-LEAK-1234'


class Clock:
    def __init__(self):
        self.now = 1000.0

    def __call__(self):
        return self.now


@pytest.fixture()
def db(tmp_path):
    return UserConfigurationDatabase(tmp_path / 'user.fdb', kdf_iterations=10_000, auto_test_unlock_key='correct horse')


@pytest.fixture()
def vault(db):
    return AIVault(db, grants=KeyGrants(Clock()))


def use(lease):
    try:
        return lease.use(lambda view: bytes(view))
    finally:
        lease.close()


# -- credentials -------------------------------------------------------------------------------------------------------------
def test_a_credential_is_stored_encrypted_resolved_as_a_lease_and_never_listed_by_value(vault, db, tmp_path):
    vault.put_secret(1, 'model-key', SECRET.decode())
    assert vault.secret_names(1) == ['model-key'] and vault.secret_names(2) == []
    lease = vault.resolve(REF, user_id=1, purpose='ai_model')
    assert use(lease) == SECRET and lease.closed
    assert SECRET not in (tmp_path / 'user.fdb').read_bytes()                  # encrypted at rest
    vault.put_secret(1, 'model-key', 'replaced')
    assert use(vault.resolve(REF, user_id=1, purpose='ai_connector')) == b'replaced'
    assert vault.delete_secret(1, 'model-key') is True and vault.delete_secret(1, 'model-key') is False


@pytest.mark.parametrize('reference', ['cde-secret://other/x', 'ai/x', 'cde-secret://ai/', 'cde-secret://ai/../x',
                                       'cde-secret://ai/' + 'a' * 81, '', None])
def test_only_well_formed_ai_references_are_resolved(vault, reference):
    with pytest.raises(CredentialError, match='Only cde-secret://ai/'):
        vault.resolve(reference, user_id=1, purpose='ai_model')
    assert parse_reference('cde-secret://ai/a.b_c-1') == 'a.b_c-1'


def test_a_credential_is_refused_for_the_wrong_purpose_user_or_value(vault):
    with pytest.raises(CredentialError, match='ai_model or ai_connector'):
        vault.resolve(REF, user_id=1, purpose='anything')
    vault.put_secret(1, 'model-key', 'x')
    with pytest.raises(CredentialError, match='not available'):
        vault.resolve(REF, user_id=2, purpose='ai_model')                       # another user's credential
    for bad in ('', b'', None, 'x' * 9000, 5):
        with pytest.raises(CredentialError, match='1 to 8192 bytes'):
            vault.put_secret(1, 'other', bad)
    with pytest.raises(CredentialError, match='Only cde-secret://ai/'):
        vault.put_secret(1, 'bad name', 'x')


def test_a_revoked_credential_is_refused_even_when_stored_or_granted(db):
    revoked = set()
    vault = AIVault(db, grants=KeyGrants(Clock()), is_revoked=lambda ref: ref in revoked)
    vault.put_secret(1, 'model-key', 'x')
    vault.grant('run-1', user_id=1, references=[REF])
    revoked.add(REF)
    with pytest.raises(CredentialError, match='revoked'):
        vault.resolve(REF, user_id=1, purpose='ai_model')
    with pytest.raises(CredentialError, match='revoked'):
        vault.resolve(REF, user_id=1, purpose='ai_model', holder='run-1')
    with pytest.raises(CredentialError, match='revoked'):
        vault.grant('run-2', user_id=1, references=[REF])


def test_every_resolution_is_audited_without_the_value(db):
    seen = []
    vault = AIVault(db, grants=KeyGrants(Clock()), audit=lambda *args: seen.append(args))
    vault.put_secret(1, 'model-key', SECRET.decode())
    use(vault.resolve(REF, user_id=1, purpose='ai_model'))
    with pytest.raises(CredentialError):
        vault.resolve('cde-secret://ai/missing', user_id=1, purpose='ai_model')
    assert seen == [(1, 'model-key', 'ai_model', 'resolved', None), (1, 'missing', 'ai_model', 'refused', None)]
    assert SECRET.decode() not in repr(seen)


# -- locking and grants -------------------------------------------------------------------------------------------------------
def test_a_locked_store_gives_nothing_and_accepts_nothing(vault, db):
    vault.put_secret(1, 'model-key', 'x')
    db.lock()
    with pytest.raises(CredentialError, match='session is locked'):
        vault.resolve(REF, user_id=1, purpose='ai_model')
    with pytest.raises(UserConfigLockedError):
        vault.put_secret(1, 'other', 'y')
    with pytest.raises(UserConfigLockedError):
        vault.secret_names(1)
    assert vault.log_key() is None
    with pytest.raises(CredentialError, match='unlocked'):
        vault.grant('run-1', user_id=1, references=[REF])


def test_a_run_given_a_grant_keeps_its_credentials_and_the_log_key_across_a_lock_and_others_do_not(vault, db):
    vault.put_secret(1, 'model-key', SECRET.decode())
    vault.put_secret(1, 'other-key', 'o')
    key = vault.log_key()
    assert vault.grant('run-1', user_id=1, references=[REF]) == {'holder': 'run-1', 'credentials': ['model-key'], 'seconds': 14400}
    db.lock()
    vault.on_lock()
    assert use(vault.resolve(REF, user_id=1, purpose='ai_model', holder='run-1')) == SECRET
    assert vault.log_key() == key                                               # the same key, from the grant
    with pytest.raises(CredentialError, match='not available'):
        vault.resolve(REF, user_id=1, purpose='ai_model', holder='run-2')       # not granted
    with pytest.raises(CredentialError, match='not available'):
        vault.resolve('cde-secret://ai/other-key', user_id=1, purpose='ai_model', holder='run-1')   # not in its list
    with pytest.raises(CredentialError, match='not available'):
        vault.resolve(REF, user_id=2, purpose='ai_model', holder='run-1')       # another user
    assert vault.release('run-1') is True and vault.release('run-1') is False
    assert vault.log_key() is None
    with pytest.raises(CredentialError, match='not available'):
        vault.resolve(REF, user_id=1, purpose='ai_model', holder='run-1')


def test_a_grant_is_all_or_nothing_bounded_in_time_and_one_per_holder(vault):
    vault.put_secret(1, 'model-key', 'x')
    with pytest.raises(CredentialError, match='missing is not stored'):
        vault.grant('run-1', user_id=1, references=[REF, 'cde-secret://ai/missing'])
    assert vault.grants.holders() == []
    for seconds in (0, 59, 86401, True, '60'):
        with pytest.raises(CredentialError, match='60 seconds to 24 hours'):
            vault.grant('run-1', user_id=1, references=[REF], seconds=seconds)
    vault.grant('run-1', user_id=1, references=[REF])
    with pytest.raises(CredentialError, match='already held'):
        vault.grant('run-1', user_id=1, references=[REF])


def test_a_grant_expires_and_its_memory_is_zeroed():
    clock = Clock()
    grants = KeyGrants(clock)
    grants.add('run-1', 1, b'k' * 32, {'a': b'secret'}, 60)
    held = grants._grants['run-1']['secrets']['a']
    assert grants.secret('run-1', 1, 'a') == b'secret'
    clock.now += 61
    assert grants.log_key() is None and grants.holders() == [] and bytes(held) == b'\x00' * 6
    grants.add('run-2', 1, b'k' * 32, {}, 60)
    assert grants.release_all() == 1 and grants.release_all() == 0


def test_the_cached_log_key_is_forgotten_at_a_lock_and_the_same_key_comes_back_on_unlock(vault, db):
    first = vault.log_key()
    assert len(first) == 32 and vault.log_key() == first and vault._cache is not None
    cached = vault._cache
    db.lock()
    vault.on_lock()
    assert vault._cache is None and bytes(cached) == b'\x00' * 32 and vault.log_key() is None
    db.unlock_with_key_only('correct horse')
    assert vault.log_key() == first                                             # created once, then stored


def test_grants_are_safe_under_concurrent_use():
    import threading
    grants = KeyGrants(Clock())
    added = []
    def add(n):
        try:
            grants.add('run-%d' % (n % 20), 1, b'k' * 32, {}, 60)
            added.append(n)
        except CredentialError:
            pass
    threads = [threading.Thread(target=add, args=(n,)) for n in range(80)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    assert len(added) == 20 and len(grants.holders()) == 20                    # one grant per holder, no matter the race


# -- the sealed event log ------------------------------------------------------------------------------------------------------
@pytest.fixture()
def sealed(tmp_path, vault, db):
    return EventStore(tmp_path / 'ai.fdb', key_provider=vault.log_key)


def raw_payloads(path):
    from pgadmin.cdeadmin.design_store.firebird_connection import open_database
    conn, _ = open_database(path)
    try:
        return [str(row[0]) for row in conn.execute('SELECT payload FROM ai_event ORDER BY seq').fetchall()]
    finally:
        conn.close()


def test_payloads_are_stored_sealed_and_read_back_while_the_key_is_available(sealed):
    first = sealed.append('plan.validated', 7, subject_id='plan-1', ref_id='k',
                          payload={'sql': 'update secrets set a = 1', 'validations': []})
    stored = raw_payloads(sealed.db_path)[0]
    assert 'update secrets' not in stored and '"enc"' in stored
    read = sealed.by_ref('plan.validated', 'k')[0]
    assert read['payload'] == {'sql': 'update secrets set a = 1', 'validations': []}
    assert read['entry_hash'] == first['entry_hash'] and sealed.verify() == (True, None)


def test_a_locked_log_cannot_be_read_or_written_but_its_chain_can_still_be_checked(sealed, db, vault):
    sealed.append('plan.validated', 7, ref_id='k', payload={'a': 1})
    db.lock()
    vault.on_lock()
    assert sealed.verify() == (True, None)                                      # the chain covers the stored form
    with pytest.raises(EventLocked, match='sealed'):
        sealed.by_ref('plan.validated', 'k')
    with pytest.raises(EventLocked, match='unlock'):
        sealed.append('plan.validated', 7, ref_id='k2', payload={'a': 2})
    assert sealed.count('plan.validated') == 1                                   # counting needs no payload
    assert [e['seq'] for e in sealed.all(raw=True)] == [1]


def test_a_run_with_a_grant_reads_and_writes_the_log_while_the_store_is_locked_and_the_user_reads_it_after(sealed, db, vault):
    vault.put_secret(1, 'model-key', 'x')
    vault.grant('run-1', user_id=1, references=[REF])
    sealed.append('plan.validated', 7, ref_id='before', payload={'when': 'before the lock'})
    db.lock()
    vault.on_lock()
    sealed.append('plan.status', 7, ref_id='during', payload={'when': 'while locked'})
    assert sealed.by_ref('plan.validated', 'before')[0]['payload'] == {'when': 'before the lock'}
    vault.release('run-1')
    with pytest.raises(EventLocked):
        sealed.by_ref('plan.status', 'during')
    db.unlock_with_key_only('correct horse')
    assert sealed.by_ref('plan.status', 'during')[0]['payload'] == {'when': 'while locked'}
    assert sealed.verify() == (True, None)


def test_earlier_plain_entries_stay_readable_beside_sealed_ones(tmp_path, vault):
    path = tmp_path / 'ai.fdb'
    EventStore(path).append('approval.issued', 7, ref_id='old', payload={'plain': True})
    store = EventStore(path, key_provider=vault.log_key)
    store.append('approval.issued', 7, ref_id='new', payload={'plain': False})
    assert [e['payload'] for e in store.all()] == [{'plain': True}, {'plain': False}]
    assert is_sealed(__import__('json').loads(raw_payloads(path)[1])) and not is_sealed({'plain': True})
    assert store.verify() == (True, None)


def test_a_sealed_entry_is_bound_to_its_place_and_a_wrong_key_opens_nothing():
    key, other = b'k' * 32, b'j' * 32
    envelope = seal(key, 'plan.status', 'event-1', {'a': 1})
    assert unseal(key, 'plan.status', 'event-1', envelope) == {'a': 1}
    for args in ((other, 'plan.status', 'event-1'), (key, 'plan.run', 'event-1'), (key, 'plan.status', 'event-2')):
        with pytest.raises(GovernanceError, match='could not be opened'):
            unseal(*args, envelope)


def test_a_sealed_event_never_carries_a_raw_secret_key(sealed):
    with pytest.raises(GovernanceError, match='Raw credential'):
        sealed.append('plan.validated', 7, payload={'apiKeyToken': 'x'})


def test_approvals_work_on_a_sealed_log_and_keep_working_for_a_granted_run_during_a_lock(sealed, db, vault):
    approvals = ApprovalService(sealed)
    sealed.append('approval.issued', 7, subject_id='plan-1', ref_id='a1', payload={'evidence': {
        'approvalId': 'a1', 'revoked': False}, 'rule': 'review'})
    vault.put_secret(1, 'model-key', 'x')
    vault.grant('run-1', user_id=1, references=[REF])
    db.lock()
    vault.on_lock()
    assert approvals.get('a1')['approvalId'] == 'a1' and approvals.epoch() == 0
    vault.release('run-1')
    with pytest.raises(EventLocked):
        approvals.get('a1')


# -- the store's own AI items ------------------------------------------------------------------------------------------------------
def test_ai_items_are_kept_apart_per_user_and_kind_and_refuse_a_locked_store(db):
    db.ai_item_put(1, 'secret', 'a', 'one')
    db.ai_item_put(1, 'other', 'a', 'two')
    db.ai_item_put(2, 'secret', 'a', 'three')
    assert [db.ai_item_get(1, 'secret', 'a'), db.ai_item_get(1, 'other', 'a'), db.ai_item_get(2, 'secret', 'a')] == [
        'one', 'two', 'three']
    assert db.ai_item_get(1, 'secret', 'missing', 'fallback') == 'fallback'
    assert db.list_user_preferences(1) == {}                                    # no preference listing can show them
    db.lock()
    for call in (lambda: db.ai_item_get(1, 'secret', 'a'), lambda: db.ai_item_put(1, 'secret', 'b', 'x'),
                 lambda: db.ai_item_delete(1, 'secret', 'a'), lambda: db.ai_item_keys(1, 'secret')):
        with pytest.raises(UserConfigLockedError):
            call()


# -- the routes -----------------------------------------------------------------------------------------------------------------------
@pytest.fixture()
def api(monkeypatch, tmp_path, vault):
    import flask_security
    from flask import Flask
    who = types.SimpleNamespace(id=1, username='dalton', roles=[types.SimpleNamespace(id=1)])
    monkeypatch.setattr(flask_security, 'current_user', who, raising=False)
    fake = types.ModuleType('pgadmin.user_login_check')
    fake.pga_login_required = lambda function: function
    monkeypatch.setitem(sys.modules, 'pgadmin.user_login_check', fake)
    from pgadmin.cdeadmin.ai_governance import routes
    state = types.SimpleNamespace(permissions=['ai.manage_model_profiles'])
    monkeypatch.setattr(routes, '_permissions', lambda app, user: list(state.permissions))
    app = Flask('ai')
    app.extensions[routes.EVENTS_KEY] = EventStore(tmp_path / 'ai.fdb')
    app.extensions[routes.VAULT_KEY] = vault
    routes.init_app(app)
    return types.SimpleNamespace(client=app.test_client(), state=state, app=app, vault=vault, routes=routes)


def test_credentials_are_stored_listed_by_name_and_removed_through_the_routes_and_the_value_never_comes_back(api):
    put = api.client.put('/cdeadmin/ai/secrets/model-key', json={'value': SECRET.decode()})
    assert put.status_code == 200 and put.get_json()['data'] == {'name': 'model-key'}
    assert SECRET.decode() not in put.get_data(as_text=True)
    listed = api.client.get('/cdeadmin/ai/secrets')
    assert listed.get_json()['data'] == {'names': ['model-key']} and SECRET.decode() not in listed.get_data(as_text=True)
    assert use(api.vault.resolve(REF, user_id=1, purpose='ai_model')) == SECRET
    assert api.client.delete('/cdeadmin/ai/secrets/model-key').get_json()['data'] == {'removed': True}


def test_the_credential_routes_need_a_manage_permission_and_say_so_when_the_session_is_locked(api, db):
    api.state.permissions = ['ai.use']
    assert api.client.put('/cdeadmin/ai/secrets/model-key', json={'value': 'x'}).status_code == 403
    assert api.client.delete('/cdeadmin/ai/secrets/model-key').status_code == 403
    api.state.permissions = ['ai.manage_connectors']
    assert api.client.put('/cdeadmin/ai/secrets/model-key', json={'value': 'x'}).status_code == 200
    assert api.client.put('/cdeadmin/ai/secrets/bad name', json={'value': 'x'}).status_code in (400, 404)
    assert api.client.put('/cdeadmin/ai/secrets/model-key', json={'value': ''}).status_code == 400
    assert api.client.put('/cdeadmin/ai/secrets/model-key', data='x', content_type='text/plain').status_code == 400
    db.lock()
    locked = api.client.put('/cdeadmin/ai/secrets/model-key', json={'value': 'y'})
    assert locked.status_code == 423 and 'locked' in locked.get_json()['errormsg']


def test_a_forced_reauthorization_voids_held_decisions_and_releases_every_grant(api):
    api.vault.put_secret(1, 'model-key', 'x')
    api.vault.grant('run-1', user_id=1, references=[REF])
    api.routes.ledger_for(api.app).hold('d1', 7, 'c', {}, 17, 60)
    api.routes.reauthorize(api.app)
    assert api.vault.grants.holders() == [] and api.routes.ledger_for(api.app)._held == {}
