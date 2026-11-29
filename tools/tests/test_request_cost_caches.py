"""The caches that keep a request from rebuilding the same data hundreds of times must stay correct.

A MariaDB expansion rebuilt every endpoint profile 33 times (about ten seconds), a dashboard re-read thousands of
descriptor files and the contract schema, and every template render opened a Firebird connection to ask whether the
vault exists. These tests pin that results are shared where read-only, copied where handed out, and refreshed when
the files change.
"""
import json
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'web'))


def test_profiles_are_built_once_and_lookups_hand_out_copies():
    from pgadmin.cdeadmin.endpoints import profiles
    profiles.clear_profile_cache()
    first = profiles._load_profiles()
    assert profiles._load_profiles() is first
    copy = profiles.registration_profile(first[0]['profile_id'])
    copy['display_name'] = 'changed by a caller'
    assert profiles._load_profiles()[0]['display_name'] != 'changed by a caller'
    assert profiles.registration_profiles()[0] is not first[0]


def test_profiles_rebuild_after_a_descriptor_file_changes(monkeypatch):
    from pgadmin.cdeadmin.endpoints import profiles
    profiles.clear_profile_cache()
    first = profiles._load_profiles()
    monkeypatch.setattr(profiles, '_PROFILE_RECHECK_SECONDS', 0.0)
    assert profiles._load_profiles() is first  # nothing changed: same object
    monkeypatch.setattr(profiles, '_source_fingerprint', lambda: ('changed',))
    assert profiles._load_profiles() is not first
    profiles.clear_profile_cache()


def test_descriptor_text_is_cached_but_every_caller_gets_its_own_object_and_sees_changes(tmp_path):
    from pgadmin.cdeadmin import ui_descriptors as d
    path = tmp_path / 'x.json'
    path.write_text(json.dumps({'a': [1]}))
    one = d._descriptor_text(path)
    assert d._descriptor_text(path) is one
    parsed = d._load_json(path)
    parsed['a'].append(2)
    assert d._load_json(path) == {'a': [1]}
    path.write_text(json.dumps({'a': [1, 2, 3]}))
    os.utime(path, ns=(time.time_ns() + 10**9, time.time_ns() + 10**9))
    assert d._load_json(path) == {'a': [1, 2, 3]}
    assert d._load_json(tmp_path / 'missing.json') is None


def test_contract_validation_shares_the_schema_but_loading_returns_a_fresh_copy():
    from pgadmin.cdeadmin.contracts.v1 import runtime
    assert runtime._shared_schema() is runtime._shared_schema()
    fresh = runtime.load_contract_schema()
    assert fresh == runtime._shared_schema() and fresh is not runtime._shared_schema()
    fresh['$defs'].clear()
    assert runtime._shared_schema()['$defs']


def test_a_positive_vault_answer_is_remembered_and_a_negative_one_is_not(tmp_path):
    from pgadmin.cdeadmin.user_config_db.service import UserConfigurationDatabase
    vault = UserConfigurationDatabase(db_path=str(tmp_path / 'v.fdb'))
    assert vault.is_vault_initialized() is False
    vault.unlock_with_key_only('a key', create_if_missing=True)
    assert vault.is_vault_initialized() is True
    opened = []
    original = vault._open_or_create_connection
    vault._open_or_create_connection = lambda **kw: opened.append(kw) or original(**kw)
    assert vault.is_vault_initialized() is True and opened == []  # no connection for a remembered vault
    (tmp_path / 'v.fdb').unlink()
    assert vault.is_vault_initialized() is False  # a vault that is gone is not reported


def test_redaction_fast_paths_give_the_same_result_as_the_full_path():
    from pgadmin.cdeadmin.security.redaction import redact, redact_text
    secret = 'Bearer abc.def password=hunter2 postgres://user:pw@host/db'
    assert redact_text(secret) == 'Bearer [REDACTED] password=[REDACTED] postgres://[REDACTED]@host/db'
    # Text with none of the trigger literals is returned unchanged; a lower-case bearer is still found.
    assert redact_text('plain column name') == 'plain column name'
    assert redact_text('a bearer xyz') == 'a Bearer [REDACTED]'
    value = {'n': 1, 'f': 1.5, 'b': True, 'none': None, 'password': 'x', 'a_token': 'y',
             'nested': [{'k': 2, 'url': 'mysql://u:p@h/d'}, ('t', 3)], 'obj': object}
    result = redact(value)
    assert result['n'] == 1 and result['f'] == 1.5 and result['b'] is True and result['none'] is None
    assert result['password'] == '[REDACTED]' and result['a_token'] == '[REDACTED]'
    assert result['nested'][0] == {'k': 2, 'url': 'mysql://[REDACTED]@h/d'} and result['nested'][1] == ['t', 3]
    assert isinstance(result['obj'], str)
    # The copy is still independent of the input.
    source = {'list': [1, 2]}
    copied = redact(source)
    copied['list'].append(3)
    assert source == {'list': [1, 2]}


def test_contract_validation_can_skip_its_copy_and_rechecks_the_schema_file_only_now_and_then(monkeypatch):
    from pgadmin.cdeadmin.contracts.v1 import runtime
    payload = {'identity': {}}
    # An invalid payload is refused either way; the copy flag only changes what a valid one returns.
    for flag in (True, False):
        try:
            runtime.validate_contract('Resource', payload, copy_result=flag)
        except runtime.ContractValidationError:
            pass
        else:
            raise AssertionError('an empty resource must be refused')
    stats = []
    original = runtime.SCHEMA_PATH.stat
    class Counting:
        def __init__(self, path):
            self.path = path
        def stat(self):
            stats.append(1)
            return original()
    monkeypatch.setattr(runtime, 'SCHEMA_PATH', Counting(runtime.SCHEMA_PATH))
    runtime._SHARED_SCHEMA['checked'] = 0.0
    for _ in range(50):
        runtime._shared_schema()
    assert len(stats) <= 1


def test_sensitive_key_cache_agrees_with_the_uncached_rule():
    from pgadmin.cdeadmin.security import redaction as r
    def rule(label, extras=()):
        label = str(label).casefold()
        extras = {str(item).casefold() for item in extras}
        if label in r.REFERENCE_KEYS:
            return label in extras
        return label in r.SENSITIVE_KEYS or label in extras or label.endswith(r.SENSITIVE_SUFFIXES)
    keys = ['password', 'Password', 'db_password', 'token', 'x_token', 'evidence_reference', 'secret_reference',
            'configuration_reference', 'name', 'position', 'api_key', 'my_secret', 'tokens', 'Authorization', '']
    for key in keys:
        assert r.is_sensitive_key(key) == rule(key), key
        assert r.is_sensitive_key(key, ['evidence_reference']) == rule(key, ['evidence_reference']), key


def test_a_shallow_mapping_copy_is_independent_at_the_top_level_only():
    from pgadmin.cdeadmin.sdk.actual_engine import _mapping
    source = {'a': 1, 'nested': {'k': [1]}}
    shallow = _mapping(source, deep=False)
    shallow['a'] = 2
    assert source['a'] == 1 and shallow['nested'] is source['nested']
    deep = _mapping(source)
    deep['nested']['k'].append(2)
    assert source['nested'] == {'k': [1]}


def test_descriptor_services_over_one_folder_share_the_resolved_bundle_and_notice_edits(tmp_path):
    import shutil
    from pgadmin.cdeadmin.ui_descriptors import UIDescriptorService, ROOT as descriptor_root
    for name in ('families', 'sqlite'):
        shutil.copytree(descriptor_root / name, tmp_path / name)
    first = UIDescriptorService(tmp_path).engine('sqlite')
    assert UIDescriptorService(tmp_path).engine('sqlite') is first  # one build for the many per-call services
    changed = tmp_path / 'sqlite' / 'capabilities.json'
    document = json.loads(changed.read_text())
    document['cost_cache_probe'] = True
    changed.write_text(json.dumps(document))
    after = UIDescriptorService(tmp_path).engine('sqlite')
    assert after is not first and after['capabilities']['cost_cache_probe'] is True
    # a family file edit rebuilds the engine bundles built on it
    family = next((tmp_path / 'families').glob('*.family.json'))
    kept = UIDescriptorService(tmp_path).engine('sqlite')
    family.write_text(family.read_text() + ' ')
    assert UIDescriptorService(tmp_path).engine('sqlite') is not kept
