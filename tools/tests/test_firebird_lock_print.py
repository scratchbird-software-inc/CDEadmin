"""Unit tests for Firebird fb_lock_print structured diagnostics and journal."""
import json
from pathlib import Path
import pytest

from pgadmin.cdeadmin.providers.firebird import lock_print as lp
from pgadmin.cdeadmin.workspace.firebird_lock_print_actions import LockPrintActions


SAMPLE_PARSED = {
    'lock_table_state': 'active',
    'header': {'version': 147},
    'owners': [{'offset': 99656, 'is_waiting': True, 'pending_count': 1, 'waits_on_offsets': [78400]},
               {'offset': 78400, 'is_waiting': False, 'pending_count': 0, 'waits_on_offsets': []}],
    'locks': [{'offset': 98480, 'series': 4, 'key': '000000003', 'key_redacted': False}],
    'requests': [], 'interactive_samples': [], 'interactive_average': None,
}


def test_descriptor_never_publishes_default_metrics():
    desc = lp.descriptor()
    assert desc['schema'] == 'scratchrobin.firebird.lock-print-api@1'
    assert desc['published_as_default_metric'] is False
    assert desc['supported_platforms'] == ['linux']


def test_option_validation_enforces_cli_dependencies_and_raw_key_confirmation():
    opts = lp.normalize_options({'owners': True, 'locks': True, 'series': 4}, database_name='owned.fdb')
    assert (opts['mode'], opts['owners'], opts['locks'], opts['series'], opts['consistent_mutex']) == ('snapshot', True, True, 4, True)

    for invalid in (
        {'owners': False, 'requests': True},
        {'owners': False, 'waiting_only': True},
        {'owners': False, 'locks': False, 'pending_only': True},
        {'locks': False, 'series': 4},
        {'series': -1},
        {'interactive_seconds': 2, 'owners': True},
        {'interactive_seconds': 5, 'timeout_seconds': 5},
        {'interactive_counters': 'xyz'},
        {'include_raw_lock_keys': True},
        {'include_raw_lock_keys': True, 'sensitive_lock_data_confirmed': True, 'confirmation': 'wrong.fdb'},
        {'extra_field': 1},
    ):
        with pytest.raises(ValueError):
            lp.normalize_options(invalid, database_name='owned.fdb')

    confirmed = lp.normalize_options({
        'include_raw_lock_keys': True,
        'sensitive_lock_data_confirmed': True,
        'confirmation': 'owned.fdb',
    }, database_name='owned.fdb')
    assert confirmed['include_raw_lock_keys'] is True

    inter = lp.normalize_options({'interactive_seconds': 2, 'interactive_interval': 1, 'interactive_counters': 'ao'})
    assert (inter['mode'], inter['interactive_seconds'], inter['interactive_interval'], inter['interactive_counters']) == ('interactive', 2, 1, 'ao')


def test_journal_enforces_one_use_owner_isolation_and_persists_no_raw_output(tmp_path):
    store_path = tmp_path / 'lock-print.json'
    journal = LockPrintActions(store_path)
    rev = journal.review('alice', 'bind-1', {'options': {'owners': True}})
    with pytest.raises(ValueError):
        journal.get('bob', 'bind-1', rev['review_id'])

    applied = journal.apply(
        'alice', 'bind-1',
        {'review_id': rev['review_id'], 'review_digest': rev['review_digest'], 'confirmed': True},
        lambda _rec: {
            'state': 'completed',
            'native_dispatched': True,
            'timed_out': False,
            'process_cleaned_up': True,
            'return_code': 0,
            'parsed': SAMPLE_PARSED,
            'sanitized_text': 'SECRET_KEY_MATERIAL_000000003',
        },
    )
    assert applied['durable_summary']['waiting_owners_observed'] == 1
    assert applied['durable_summary']['raw_output_persisted'] is False
    persisted_raw = store_path.read_text()
    assert '000000003' not in persisted_raw
    assert 'SECRET_KEY_MATERIAL' not in persisted_raw

    # Replay must be refused.
    with pytest.raises(ValueError, match='already consumed'):
        journal.apply(
            'alice', 'bind-1',
            {'review_id': rev['review_id'], 'review_digest': rev['review_digest'], 'confirmed': True},
            lambda _rec: {},
        )
