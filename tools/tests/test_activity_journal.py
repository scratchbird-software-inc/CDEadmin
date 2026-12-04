"""The activity journal (foundation F4; PM-D12; work queue item 13).

Runs against a real embedded Firebird file, like the other store tests: select the
Firebird runtime first (``eval "$(python tools/development/firebird_runtime.py --env)"``).
"""
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
WEB = ROOT / 'web'
if str(WEB) not in sys.path:
    sys.path.insert(0, str(WEB))

from pgadmin.cdeadmin.design_store import (  # noqa: E402
    ActivityJournal, DesignStoreNotFound, JournalError,
)
from pgadmin.cdeadmin.design_store.activity_journal import utc_text  # noqa: E402

NOW = datetime(2026, 12, 3, 12, 0, 0, tzinfo=timezone.utc)


def at(minutes=0, days=0):
    return NOW + timedelta(minutes=minutes, days=days)


@pytest.fixture()
def journal(tmp_path):
    return ActivityJournal(db_path=tmp_path / 'activity_journal.fdb')


# ---- writing and reading ----------------------------------------------------------

def test_a_users_entries_come_back_in_time_order(journal):
    journal.record(1, 'query.run', 'sql_editor', occurred_at=at(2), summary='second')
    journal.record(1, 'query.run', 'sql_editor', occurred_at=at(1), summary='first')
    journal.record(1, 'query.run', 'sql_editor', occurred_at=at(3), summary='third')
    assert [e['summary'] for e in journal.entries(1, newest_first=False)] == [
        'first', 'second', 'third']
    assert [e['summary'] for e in journal.entries(1)] == ['third', 'second', 'first']
    assert [e['summary'] for e in journal.entries(1, limit=2)] == ['third', 'second']


def test_text_order_is_time_order_even_with_equal_seconds(journal):
    assert utc_text(at(0)) < utc_text(at(0) + timedelta(microseconds=5))
    assert utc_text(at(0)).endswith('.000000Z')
    journal.record(1, 'query.run', 'x', occurred_at=at(0) + timedelta(microseconds=5), summary='b')
    journal.record(1, 'query.run', 'x', occurred_at=at(0), summary='a')
    assert [e['summary'] for e in journal.entries(1, newest_first=False)] == ['a', 'b']


def test_a_time_needs_its_zone(journal):
    with pytest.raises(JournalError, match='time zone'):
        journal.record(1, 'query.run', 'x', occurred_at=datetime(2026, 12, 3, 12, 0))


def test_filters(journal):
    journal.query_run(1, 'postgresql', 'orders', 120, 'ok', endpoint_id='e1', statement_kind='select')
    journal.query_run(1, 'postgresql', 'orders', 90, 'failed', endpoint_id='e1')
    journal.connection_event(1, 'dropped', 'e2', engine='mysql', target='billing')
    only_failed = journal.entries(1, outcome='failed')
    assert len(only_failed) == 1 and only_failed[0]['duration_ms'] == 90
    assert len(journal.entries(1, kinds=['connection.dropped'])) == 1
    assert len(journal.entries(1, subject_kind='connection', subject_id='e1')) == 2
    assert journal.entries(1, since=datetime.now(timezone.utc) + timedelta(days=1)) == []
    assert len(journal.entries(1, until=datetime.now(timezone.utc) + timedelta(days=1))) == 3


def test_the_common_events_are_spelled_one_way(journal):
    q = journal.query_run(1, 'postgresql', 'orders', 120, 'ok', endpoint_id='e1', statement_kind='select')
    assert (q['kind'], q['source'], q['engine'], q['target']) == ('query.run', 'sql_editor', 'postgresql', 'orders')
    assert q['attrs'] == {'statement_kind': 'SELECT'} and q['duration_ms'] == 120
    op = journal.operation_applied(1, 'create', 'table', 'unknown', engine='mysql', target='billing', receipt_id='r-1')
    assert op['outcome'] == 'unknown' and op['reference'] == 'r-1' and op['attrs'] == {'operation': 'create'}
    c = journal.connection_event(1, 'dropped', 'e2', reason='server closed the connection')
    assert c['kind'] == 'connection.dropped' and c['subject_id'] == 'e2'
    j = journal.job_run(1, 'refresh', 'job-9', 'failed', duration_ms=40000)
    assert j['kind'] == 'job.refresh'
    with pytest.raises(JournalError):
        journal.connection_event(1, 'exploded', 'e2')
    with pytest.raises(JournalError):
        journal.job_run(1, 'Bad Kind', 'j', 'ok')


def test_an_unknown_outcome_stays_unknown(journal):
    assert journal.record(1, 'operation.applied', 'x', outcome='unknown')['outcome'] == 'unknown'
    with pytest.raises(JournalError, match='outcome'):
        journal.record(1, 'operation.applied', 'x', outcome='probably fine')


def test_bad_entries_are_refused(journal):
    for kwargs in (
            dict(kind='run'), dict(kind='Query.Run'),
            dict(source=' '), dict(summary='x' * 301),
            dict(duration_ms=-1), dict(duration_ms=1.5),
            dict(target='bad\x00name'), dict(subject_id='x' * 201)):
        args = dict(kind='query.run', source='x')
        args.update(kwargs)
        with pytest.raises(JournalError):
            journal.record(1, args.pop('kind'), args.pop('source'), **args)
    for user in (0, -1, None, '1', True):
        with pytest.raises(JournalError):
            journal.record(user, 'query.run', 'x')


# ---- privacy ------------------------------------------------------------------------

def test_the_journal_says_that_a_statement_ran_not_what_it_said(journal):
    for text in ('SELECT * FROM customers', 'update orders set a = 1',
                 'DROP TABLE x', 'CREATE USER bob IDENTIFIED BY \'pw\'',
                 'connect postgres://u:secret@host/db', 'the PASSWORD is hunter2'):
        with pytest.raises(JournalError):
            journal.record(1, 'query.run', 'x', summary=text)
        with pytest.raises(JournalError):
            journal.record(1, 'query.run', 'x', attrs={'note': text})
    assert journal.entries(1) == []
    # an ordinary sentence that merely mentions a word is fine
    journal.record(1, 'query.run', 'x', summary='A statement ran on orders; selected rows came back')


def test_details_are_short_and_never_secrets(journal):
    ok = journal.record(1, 'query.run', 'x', attrs={'statement_kind': 'SELECT', 'rows_known': True, 'count': 3})
    assert ok['attrs'] == {'statement_kind': 'SELECT', 'rows_known': True, 'count': 3}
    for bad in ({'password': 'x'}, {'api_key': 'x'}, {'Token': 'x'}, {'auth_header': 'x'},
                {'BadName': 1}, {'a': [1]}, {'a': {'b': 1}}, {'a': 'x' * 201},
                {f'k{i}': i for i in range(11)}, 'not a dict'):
        with pytest.raises(JournalError):
            journal.record(1, 'query.run', 'x', attrs=bad)


def test_a_chosen_statement_is_kept_for_its_owner_and_the_choice_is_recorded(journal):
    entry = journal.query_run(1, 'postgresql', 'orders', 120, 'ok')
    assert entry['has_statement'] is False and journal.statement(1, entry['id']) is None
    kept = journal.include_statement(1, entry['id'], 'SELECT id FROM orders WHERE total > 100')
    assert kept['has_statement'] is True
    assert journal.statement(1, entry['id']) == 'SELECT id FROM orders WHERE total > 100'
    kinds = [e['kind'] for e in journal.entries(1, newest_first=False)]
    assert kinds == ['query.run', 'journal.statement_included']
    again = journal.entries(1, kinds=['journal.statement_included'])[0]
    assert again['reference'] == entry['id']
    assert 'SELECT' not in repr(again)          # the record of the choice has no text


def test_a_statement_with_a_credential_or_too_large_is_not_kept(journal):
    entry = journal.query_run(1, 'mysql', 'billing', 5, 'ok')
    for text in ("CREATE USER a IDENTIFIED BY 'x'", 'mysql://u:p@h/db', 'set PASSWORD = 1'):
        with pytest.raises(JournalError, match='credential'):
            journal.include_statement(1, entry['id'], text)
    with pytest.raises(JournalError, match='64 KiB'):
        journal.include_statement(1, entry['id'], 'x' * 70000)
    with pytest.raises(JournalError, match='required'):
        journal.include_statement(1, entry['id'], '  ')
    assert journal.statement(1, entry['id']) is None


def test_nobody_reads_or_changes_another_users_entries(journal):
    mine = journal.query_run(1, 'postgresql', 'orders', 1, 'ok')
    journal.query_run(2, 'postgresql', 'orders', 1, 'ok')
    assert [e['id'] for e in journal.entries(1)] == [mine['id']]
    assert len(journal.entries(2)) == 1 and journal.entries(2)[0]['id'] != mine['id']
    journal.include_statement(1, mine['id'], 'SELECT 1')
    with pytest.raises(DesignStoreNotFound):
        journal.statement(2, mine['id'])
    with pytest.raises(DesignStoreNotFound):
        journal.include_statement(2, mine['id'], 'SELECT 2')
    assert not hasattr(journal, 'disable') and not hasattr(journal, 'clear')


# ---- keeping --------------------------------------------------------------------------

def test_ninety_days_by_default_and_changeable_per_user(journal):
    assert journal.retention_days(1) == 90
    assert journal.set_retention(1, 30) == 30 and journal.retention_days(1) == 30
    assert journal.retention_days(2) == 90
    for bad in (0, 366, -5, 1.5, '30', True):
        with pytest.raises(JournalError):
            journal.set_retention(1, bad)
    assert journal.retention_days(1) == 30


def test_purge_removes_what_is_older_than_the_users_own_retention(journal):
    journal.record(1, 'query.run', 'x', occurred_at=at(days=-100), summary='old')
    journal.record(1, 'query.run', 'x', occurred_at=at(days=-40), summary='forty')
    journal.record(1, 'query.run', 'x', occurred_at=at(days=-1), summary='recent')
    journal.record(2, 'query.run', 'x', occurred_at=at(days=-40), summary='other user, forty')
    assert journal.purge(NOW) == 1
    assert sorted(e['summary'] for e in journal.entries(1)) == ['forty', 'recent']
    journal.set_retention(1, 30)
    assert journal.purge(NOW) == 1
    assert [e['summary'] for e in journal.entries(1)] == ['recent']
    assert len(journal.entries(2)) == 1                     # their 90 days still hold
    assert journal.purge(NOW) == 0


def test_a_purged_entry_takes_its_statement_with_it(journal):
    old = journal.record(1, 'query.run', 'x', occurred_at=at(days=-100))
    journal.include_statement(1, old['id'], 'SELECT 1')
    journal.purge(NOW)
    with pytest.raises(DesignStoreNotFound):
        journal.statement(1, old['id'])
    rows = journal._run(lambda c: c.execute('SELECT COUNT(*) AS n FROM journal_statement').fetchall())
    assert rows[0]['n'] == 0


# ---- sharing with an incident --------------------------------------------------------

def test_an_incident_reads_only_what_the_owner_shared(journal):
    journal.record(1, 'connection.dropped', 'c', occurred_at=at(0), summary='dropped')
    journal.record(1, 'query.run', 'sql_editor', occurred_at=at(10), summary='in window')
    journal.record(1, 'query.run', 'sql_editor', occurred_at=at(500), summary='after')
    journal.record(2, 'query.run', 'sql_editor', occurred_at=at(10), summary='another user')
    journal.share(1, 'incident', 'INC-14', at(-5), at(60))
    shared = journal.shared_entries('incident', 'INC-14')
    texts = [e['summary'] for e in shared]
    assert 'in window' in texts and 'dropped' in texts
    assert 'after' not in texts and 'another user' not in texts
    assert all(e['user_id'] == 1 for e in shared)
    assert journal.shared_entries('incident', 'INC-99') == []
    assert [e['occurred_at'] for e in shared] == sorted(e['occurred_at'] for e in shared)


def test_a_shared_incident_never_sees_statement_text(journal):
    entry = journal.record(1, 'query.run', 'sql_editor', occurred_at=at(1))
    journal.include_statement(1, entry['id'], 'SELECT secret_looking_but_allowed FROM t')
    journal.share(1, 'incident', 'INC-14', at(0), at(10))
    shared = journal.shared_entries('incident', 'INC-14')
    assert any(e['id'] == entry['id'] and e['has_statement'] for e in shared)
    assert 'secret_looking_but_allowed' not in repr(shared)


def test_a_share_is_recorded_and_can_be_withdrawn(journal):
    journal.share(1, 'incident', 'INC-14', at(0), at(10))
    assert [e['kind'] for e in journal.entries(1)] == ['journal.shared']
    journal.unshare(1, 'incident', 'INC-14')
    assert journal.shared_entries('incident', 'INC-14') == []
    with pytest.raises(JournalError, match='ends before'):
        journal.share(1, 'incident', 'INC-15', at(10), at(0))


def test_the_window_of_a_share_is_kept_past_the_retention(journal):
    old = journal.record(1, 'connection.dropped', 'c', occurred_at=at(days=-120), summary='the night it broke')
    journal.record(1, 'query.run', 'x', occurred_at=at(days=-110), summary='outside the share')
    journal.share(1, 'incident', 'INC-14', at(days=-120, minutes=-5), at(days=-120, minutes=5))
    journal.purge(NOW)
    kept = [e['summary'] for e in journal.entries(1)]
    assert 'the night it broke' in kept and 'outside the share' not in kept
    journal.unshare(1, 'incident', 'INC-14')
    journal.purge(NOW)
    assert old['id'] not in [e['id'] for e in journal.entries(1)]


def test_sharing_again_replaces_the_window(journal):
    journal.share(1, 'incident', 'INC-14', at(0), at(10))
    journal.record(1, 'query.run', 'x', occurred_at=at(30), summary='later')
    assert 'later' not in [e['summary'] for e in journal.shared_entries('incident', 'INC-14')]
    journal.share(1, 'incident', 'INC-14', at(0), at(60))
    assert 'later' in [e['summary'] for e in journal.shared_entries('incident', 'INC-14')]
    rows = journal._run(lambda c: c.execute('SELECT COUNT(*) AS n FROM journal_share').fetchall())
    assert rows[0]['n'] == 1
