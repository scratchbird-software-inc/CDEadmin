"""The asset registry in the Project Manager's work store (docs/PROJECT_MANAGER.md section 7; work queue item 18).

Runs against a real embedded Firebird file, like the other store tests: select the Firebird runtime first
(``eval "$(python tools/development/firebird_runtime.py --env)"``).
"""
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / 'web')]
from pgadmin.cdeadmin.work_store import WorkStore, WorkStoreConflict, WorkStoreError, WorkStoreNotFound  # noqa: E402
from pgadmin.cdeadmin.work_store.asset_fields import AssetFieldError, STARTER_TYPES  # noqa: E402
from pgadmin.cdeadmin.work_store.assets import AssetRegistry, asset_status  # noqa: E402

NOW = datetime(2026, 12, 4, 12, 0, tzinfo=timezone.utc)
TODAY = NOW.date()


class Clock:
    def __init__(self):
        self.now = NOW

    def __call__(self):
        return self.now

    def advance(self, **kw):
        self.now += timedelta(**kw)


@pytest.fixture()
def clock():
    return Clock()


@pytest.fixture()
def registry(tmp_path, clock):
    return AssetRegistry(WorkStore(tmp_path / 'work.fdb'), clock=clock)


def type_named(registry, name):
    return next(t for t in registry.list_types() if t['name'] == name)


def day(offset):
    return (TODAY + timedelta(days=offset)).isoformat()


@pytest.fixture()
def licence(registry):
    return type_named(registry, 'Licence')


# -- types ------------------------------------------------------------------------------------------------------
def test_the_starter_types_exist_and_a_deleted_one_does_not_come_back(registry, tmp_path, clock):
    assert [t['name'] for t in registry.list_types()] == sorted(name for name, _, _ in STARTER_TYPES)
    assert all(t['starter'] for t in registry.list_types())
    registry.delete_type(type_named(registry, 'Laptop')['id'])
    again = AssetRegistry(WorkStore(tmp_path / 'work.fdb'), clock=clock)            # a restart
    names = [t['name'] for t in again.list_types()]
    assert 'Laptop' not in names and len(names) == len(STARTER_TYPES) - 1


def test_a_type_has_a_unique_name_and_typed_fields(registry):
    created = registry.create_type('Rack', [{'key': 'u', 'label': 'Rack units', 'type': 'number'},
                                            {'key': 'row', 'label': 'Row', 'type': 'choice', 'choices': ['A', 'B']}])
    assert created['fields'][1]['choices'] == ['A', 'B'] and created['version'] == 1
    with pytest.raises(WorkStoreError, match='already exists'):
        registry.create_type('rack')                                                # case does not make a new type
    with pytest.raises(WorkStoreError, match='already exists'):
        registry.update_type(created['id'], name='Licence')


@pytest.mark.parametrize('fields, message', [
    ('x', 'list of at most'), ([1], 'not an object'),
    ([{'key': 'Bad Key', 'label': 'L', 'type': 'text'}], 'lower case'),
    ([{'key': 'name', 'label': 'L', 'type': 'text'}], 'not one of'),
    ([{'key': 'a', 'label': '', 'type': 'text'}], 'required'),
    ([{'key': 'a', 'label': 'A', 'type': 'file'}], 'is one of'),
    ([{'key': 'a', 'label': 'A', 'type': 'choice'}], 'from 1 to 50 choices'),
    ([{'key': 'a', 'label': 'A', 'type': 'choice', 'choices': ['x', 'X']}], 'twice'),
    ([{'key': 'a', 'label': 'A', 'type': 'text', 'choices': ['x']}], 'Only a choice field'),
    ([{'key': 'a', 'label': 'A', 'type': 'text', 'date_role': 'expiry'}], 'Only a date field'),
    ([{'key': 'a', 'label': 'A', 'type': 'date', 'date_role': 'soon'}], 'Only a date field'),
    ([{'key': 'a', 'label': 'A', 'type': 'text'}, {'key': 'a', 'label': 'B', 'type': 'text'}], 'same key'),
    ([{'key': 'a', 'label': 'A', 'type': 'text'}, {'key': 'b', 'label': 'a', 'type': 'text'}], 'labels must differ'),
    ([{'key': 'a', 'label': 'Name', 'type': 'text'}], 'labels must differ'),
])
def test_a_field_list_that_cannot_work_is_refused_and_creates_nothing(registry, fields, message):
    before = len(registry.list_types())
    with pytest.raises(AssetFieldError, match=message):
        registry.create_type('Broken', fields)
    assert len(registry.list_types()) == before


def test_changing_a_type_keeps_the_data_and_it_returns_with_the_field(registry):
    t = registry.create_type('Phone', [{'key': 'imei', 'label': 'IMEI', 'type': 'text'},
                                       {'key': 'colour', 'label': 'Colour', 'type': 'text'}])
    asset = registry.create_asset(1, t['id'], 'Pixel', {'imei': '123', 'colour': 'blue'})
    changed = registry.update_type(t['id'], fields=[{'key': 'imei', 'label': 'IMEI', 'type': 'text'}])
    assert changed['kept_values'] == {'colour': 1} and changed['version'] == 2
    seen = registry.get_asset(asset['id'])
    assert seen['values'] == {'imei': '123'} and seen['kept_values'] == {'colour': 'blue'}      # kept, not shown as a field
    registry.update_type(t['id'], fields=[{'key': 'imei', 'label': 'IMEI', 'type': 'text'},
                                          {'key': 'colour', 'label': 'Colour', 'type': 'text'}])
    assert registry.get_asset(asset['id'])['values']['colour'] == 'blue'                          # back with its field
    with pytest.raises(WorkStoreConflict, match='changed since you read it'):
        registry.update_type(t['id'], name='Mobile', expected_version=1)


def test_a_type_with_assets_cannot_be_deleted_until_they_are_gone(registry):
    t = registry.create_type('Thing', [])
    a = registry.create_asset(1, t['id'], 'One')
    with pytest.raises(WorkStoreError, match='still has 1 asset'):
        registry.delete_type(t['id'])
    registry.delete_asset(1, a['id'])
    with pytest.raises(WorkStoreError, match='deleted ones|purge the deleted'):
        registry.delete_type(t['id'])
    registry.purge_asset(a['id'])
    registry.delete_type(t['id'])
    with pytest.raises(WorkStoreNotFound):
        registry.get_type(t['id'])


# -- values -----------------------------------------------------------------------------------------------------
def test_every_kind_of_value_is_stored_in_its_normal_form(registry, licence):
    other = registry.create_asset(1, licence['id'], 'Other')
    t = registry.create_type('Everything', [
        {'key': 't', 'label': 'Text', 'type': 'text'}, {'key': 'n', 'label': 'Number', 'type': 'number'},
        {'key': 'd', 'label': 'Date', 'type': 'date'}, {'key': 'c', 'label': 'Choice', 'type': 'choice', 'choices': ['Yes', 'No']},
        {'key': 'p', 'label': 'Person', 'type': 'person'}, {'key': 'a', 'label': 'Asset', 'type': 'link_asset'},
        {'key': 'k', 'label': 'Connection', 'type': 'link_connection'}, {'key': 'u', 'label': 'Link', 'type': 'url'}])
    asset = registry.create_asset(1, t['id'], 'All', {
        't': '  hello ', 'n': '12.50', 'd': '2027-02-01', 'c': 'yes', 'p': 'Ana', 'a': other['id'].upper(),
        'k': 'orders-pg', 'u': 'https://example.org/x'})
    assert asset['values'] == {'t': 'hello', 'n': 12.5, 'd': '2027-02-01', 'c': 'Yes', 'p': 'Ana', 'a': other['id'],
                               'k': 'orders-pg', 'u': 'https://example.org/x'}
    assert registry.create_asset(1, t['id'], 'Whole', {'n': '7'})['values']['n'] == 7 and isinstance(
        registry.get_asset(registry.list_assets(t['id'])['assets'][0]['id'])['values'].get('n', 0), (int, float))


@pytest.mark.parametrize('values, message', [
    ({'n': 'abc'}, 'must be a number'), ({'n': 'NaN'}, 'must be a finite number'), ({'n': True}, 'must be a number'),
    ({'n': '1e99'}, 'too large'), ({'d': '01/02/2027'}, 'YYYY-MM-DD'), ({'d': '2027-02-30'}, 'YYYY-MM-DD'),
    ({'c': 'Maybe'}, 'must be one of: Yes, No'), ({'u': 'ftp://x.org'}, 'http:// or https://'),
    ({'u': 'https://user:pw@example.org/'}, 'carries a password'), ({'u': 'https://a b.org'}, 'http:// or https://'),
    ({'t': 'postgres://admin:secret@host/db'}, 'carries a password'), ({'a': 'not-an-id'}, 'must name an asset'),
    ({'a': '11111111-1111-4111-8111-111111111111'}, 'does not exist'), ({'t': 'x' * 2001}, 'at most 2000'),
    ({'p': 'two\nlines'}, 'one line'), ({'nope': 'x'}, 'has no field "nope"'), ({'t': 5}, 'must be text'),
])
def test_a_value_that_does_not_fit_its_field_is_refused_and_nothing_is_stored(registry, values, message):
    t = registry.create_type('Strict', [
        {'key': 't', 'label': 'Text', 'type': 'text'}, {'key': 'n', 'label': 'Number', 'type': 'number'},
        {'key': 'd', 'label': 'Date', 'type': 'date'}, {'key': 'c', 'label': 'Choice', 'type': 'choice', 'choices': ['Yes', 'No']},
        {'key': 'p', 'label': 'Person', 'type': 'person'}, {'key': 'a', 'label': 'Asset', 'type': 'link_asset'},
        {'key': 'u', 'label': 'Link', 'type': 'url'}])
    with pytest.raises(AssetFieldError, match=message):
        registry.create_asset(1, t['id'], 'X', values)
    assert registry.list_assets(t['id'])['total'] == 0


def test_a_required_field_and_the_name_must_be_given(registry):
    t = registry.create_type('Needs', [{'key': 'owner', 'label': 'Owner', 'type': 'person', 'required': True}])
    with pytest.raises(AssetFieldError, match='Owner is required'):
        registry.create_asset(1, t['id'], 'X', {})
    with pytest.raises(AssetFieldError, match='name is required'):
        registry.create_asset(1, t['id'], '  ', {'owner': 'Ana'})
    asset = registry.create_asset(1, t['id'], 'X', {'owner': 'Ana'})
    with pytest.raises(AssetFieldError, match='Owner is required'):
        registry.update_asset(1, asset['id'], values={'owner': None})                 # cannot clear a required value
    assert registry.update_asset(1, asset['id'], values={'owner': 'Bo'})['values']['owner'] == 'Bo'


# -- changing, history, restoring ------------------------------------------------------------------------------------
def test_every_change_is_history_with_who_when_and_what(registry, licence, clock):
    asset = registry.create_asset(1, licence['id'], 'Suite', {'seats': 5})
    clock.advance(minutes=5)
    registry.update_asset(2, asset['id'], name='Suite Pro', values={'seats': 8, 'vendor': 'Acme'})
    clock.advance(minutes=5)
    unchanged = registry.update_asset(2, asset['id'], values={'seats': 8})
    assert unchanged['changed'] is False and unchanged['version'] == 2                    # no change, no new version
    history = registry.history(asset['id'])
    assert [h['version'] for h in history] == [2, 1]
    newest = history[0]
    assert (newest['action'], newest['changed_by']) == ('update', 2) and newest['changed_at'].startswith('2026-12-04T12:05')
    assert newest['changes'] == {'name': ['Suite', 'Suite Pro'], 'seats': [5, 8], 'vendor': [None, 'Acme']}
    assert newest['snapshot'] == {'name': 'Suite Pro', 'values': {'seats': 8, 'vendor': 'Acme'}, 'deleted': False}
    assert history[1]['action'] == 'create' and history[1]['changed_by'] == 1


def test_a_value_is_cleared_with_none_and_an_asset_can_be_restored_to_an_earlier_state(registry, licence):
    asset = registry.create_asset(1, licence['id'], 'Suite', {'seats': 5, 'vendor': 'Acme'})
    registry.update_asset(1, asset['id'], values={'vendor': None, 'seats': 9})
    registry.update_asset(1, asset['id'], name='Renamed')
    restored = registry.restore_version(3, asset['id'], 1)
    assert (restored['name'], restored['values']) == ('Suite', {'seats': 5, 'vendor': 'Acme'})
    assert restored['version'] == 4 and restored['changed'] is True                       # a restore is a new version
    top = registry.history(asset['id'])[0]
    assert top['action'] == 'restore_version' and top['changes']['restored_from'] == [None, 1] and top['changed_by'] == 3
    assert registry.restore_version(3, asset['id'], 1)['changed'] is False                 # already that state
    with pytest.raises(WorkStoreNotFound, match='no version 99'):
        registry.restore_version(1, asset['id'], 99)


def test_a_change_made_by_someone_else_is_never_overwritten_silently(registry, licence):
    asset = registry.create_asset(1, licence['id'], 'Suite')
    registry.update_asset(2, asset['id'], values={'seats': 1}, expected_version=1)
    with pytest.raises(WorkStoreConflict, match='version 2, not 1'):
        registry.update_asset(1, asset['id'], values={'seats': 2}, expected_version=1)
    with pytest.raises(WorkStoreConflict):
        registry.delete_asset(1, asset['id'], expected_version=1)
    with pytest.raises(WorkStoreConflict):
        registry.restore_version(1, asset['id'], 1, expected_version=1)
    assert registry.get_asset(asset['id'])['values']['seats'] == 1


def test_deleting_is_reversible_and_purging_is_a_separate_act_that_a_link_blocks(registry, licence):
    a = registry.create_asset(1, licence['id'], 'A', {'seats': 3})
    cert = type_named(registry, 'Certificate')
    c = registry.create_asset(1, cert['id'], 'Cert', {'used_by': a['id']})
    deleted = registry.delete_asset(1, a['id'])
    assert deleted['deleted_at'] and registry.list_assets(licence['id'])['total'] == 0
    assert registry.list_assets(licence['id'], include_deleted=True)['total'] == 1
    with pytest.raises(WorkStoreError, match='deleted; restore it'):
        registry.update_asset(1, a['id'], values={'seats': 4})
    with pytest.raises(AssetFieldError, match='does not exist'):                           # nothing new can point to it
        registry.update_asset(1, c['id'], values={'used_by': a['id']})
    back = registry.restore_asset(1, a['id'])
    assert back['deleted_at'] is None and back['values'] == {'seats': 3}
    assert [h['action'] for h in registry.history(a['id'])] == ['restore', 'delete', 'create']
    with pytest.raises(WorkStoreError, match='Only a deleted asset'):
        registry.purge_asset(a['id'])
    registry.delete_asset(1, a['id'])
    with pytest.raises(WorkStoreError, match='still points to this one'):
        registry.purge_asset(a['id'])
    registry.update_asset(1, c['id'], values={'used_by': None})
    registry.purge_asset(a['id'])
    with pytest.raises(WorkStoreNotFound):
        registry.history(a['id'])


# -- status -----------------------------------------------------------------------------------------------------
@pytest.mark.parametrize('offset, state', [(-1, 'expired'), (0, 'due_soon'), (30, 'due_soon'), (31, 'ok'), (400, 'ok')])
def test_status_comes_from_the_marked_date_with_a_30_day_warning(offset, state):
    fields = [{'key': 'ends', 'label': 'Ends', 'type': 'date', 'date_role': 'expiry'}]
    status = asset_status(fields, {'ends': day(offset)}, TODAY)
    assert (status['state'], status['days'], status['field']) == (state, offset, 'ends')


def test_an_asset_with_no_marked_date_is_not_tracked_and_the_worst_date_wins():
    fields = [{'key': 'bought', 'label': 'Bought', 'type': 'date'},
              {'key': 'renews', 'label': 'Renews', 'type': 'date', 'date_role': 'renewal'},
              {'key': 'ends', 'label': 'Ends', 'type': 'date', 'date_role': 'expiry'}]
    assert asset_status(fields, {'bought': day(-900)}, TODAY)['state'] == 'not_tracked'      # an unmarked date does not count
    assert asset_status(fields, {}, TODAY)['label'] == 'not tracked'
    worst = asset_status(fields, {'renews': day(200), 'ends': day(-3)}, TODAY)
    assert (worst['state'], worst['field'], worst['date_role']) == ('expired', 'ends', 'expiry')
    soon = asset_status(fields, {'renews': day(10), 'ends': day(20)}, TODAY)
    assert (soon['state'], soon['field']) == ('due_soon', 'renews')                           # the earlier of the worst state
    assert asset_status(fields, {'renews': day(45)}, TODAY, due_soon_days=60)['state'] == 'due_soon'


def test_status_follows_the_clock_and_each_asset_carries_it(registry, licence, clock):
    asset = registry.create_asset(1, licence['id'], 'Suite', {'renews': day(40)})
    assert asset['status']['state'] == 'ok'
    clock.advance(days=15)
    assert registry.get_asset(asset['id'])['status']['state'] == 'due_soon'
    clock.advance(days=30)
    assert registry.get_asset(asset['id'])['status']['state'] == 'expired'


# -- listing ----------------------------------------------------------------------------------------------------
@pytest.fixture()
def stocked(registry, licence):
    rows = [('Alpha', 'Acme', 10, day(5)), ('Bravo', 'Beta Co', 3, day(-2)), ('Charlie', 'Acme', None, day(90)),
            ('Delta', 'Delta Inc', 7, None)]
    for name, vendor, seats, renews in rows:
        registry.create_asset(1, licence['id'], name, {'vendor': vendor, 'seats': seats, 'renews': renews})
    return licence


def names(page):
    return [a['name'] for a in page['assets']]


def test_assets_are_listed_searched_filtered_sorted_and_paged(registry, stocked):
    t = stocked['id']
    assert names(registry.list_assets(t)) == ['Alpha', 'Bravo', 'Charlie', 'Delta']
    assert names(registry.list_assets(t, query='ACME')) == ['Alpha', 'Charlie']                  # name or any text value
    assert names(registry.list_assets(t, filters={'vendor': 'acme'})) == ['Alpha', 'Charlie']
    assert names(registry.list_assets(t, status='expired')) == ['Bravo']
    assert names(registry.list_assets(t, status='not_tracked')) == ['Delta']
    assert names(registry.list_assets(t, sort='seats')) == ['Bravo', 'Delta', 'Alpha', 'Charlie']   # none last
    assert names(registry.list_assets(t, sort='seats', descending=True)) == ['Alpha', 'Delta', 'Bravo', 'Charlie']
    assert names(registry.list_assets(t, sort='status')) == ['Bravo', 'Alpha', 'Charlie', 'Delta']  # worst first
    page = registry.list_assets(t, limit=2, offset=1)
    assert (page['total'], names(page)) == (4, ['Bravo', 'Charlie'])


@pytest.mark.parametrize('arguments, message', [
    ({'sort': 'nope'}, 'Cannot sort'), ({'filters': {'nope': 'x'}}, 'Cannot filter'), ({'status': 'late'}, 'Status is one of'),
    ({'limit': 0}, 'from 1 to'), ({'limit': 5000}, 'from 1 to'), ({'offset': -1}, 'from 1 to'),
])
def test_a_listing_that_asks_for_nonsense_is_refused(registry, stocked, arguments, message):
    with pytest.raises(WorkStoreError, match=message):
        registry.list_assets(stocked['id'], **arguments)


# -- bulk change ------------------------------------------------------------------------------------------------
def test_a_bulk_change_shows_what_it_will_do_and_does_all_of_it_or_none(registry, stocked):
    t = stocked['id']
    ids = [a['id'] for a in registry.list_assets(t)['assets']]
    preview = registry.bulk_preview(t, ids, {'vendor': 'Acme'})
    assert (preview['applied'], preview['changed'], preview['unchanged']) == (False, 2, 2)         # Alpha and Charlie are already Acme
    assert preview['assets'][1]['changes'] == {'vendor': ['Beta Co', 'Acme']}
    assert [a['values']['vendor'] for a in registry.list_assets(t)['assets']] == ['Acme', 'Beta Co', 'Acme', 'Delta Inc']
    versions = {a['id']: a['version'] for a in registry.list_assets(t)['assets']}
    with pytest.raises(AssetFieldError, match='must be a number'):                                # one bad value: nothing changes
        registry.bulk_apply(1, t, ids, {'seats': 'lots'})
    with pytest.raises(WorkStoreConflict):                                                        # one moved: nothing changes
        registry.bulk_apply(1, t, ids, {'vendor': 'Acme'}, expected_versions={**versions, ids[1]: 99})
    assert [a['values']['vendor'] for a in registry.list_assets(t)['assets']] == ['Acme', 'Beta Co', 'Acme', 'Delta Inc']
    done = registry.bulk_apply(1, t, ids, {'vendor': 'Acme'}, expected_versions=versions)
    assert done['applied'] and done['changed'] == 2 and done['batch_id']
    assert {a['values']['vendor'] for a in registry.list_assets(t)['assets']} == {'Acme'}
    h = registry.history(ids[1])[0]
    assert h['action'] == 'bulk' and h['batch_id'] == done['batch_id'] and h['changes'] == {'vendor': ['Beta Co', 'Acme']}
    with pytest.raises(WorkStoreError, match='from 1 to 5000'):
        registry.bulk_preview(t, [], {'vendor': 'x'})


# -- reminders --------------------------------------------------------------------------------------------------
def test_reminders_reach_the_attention_feed_once_and_clear_when_no_longer_due(registry, licence, clock, tmp_path):
    from pgadmin.cdeadmin.user_dashboard.attention import AttentionFeed
    from pgadmin.cdeadmin.workspace.shell_authority import ShellAuthorityStore
    feed = AttentionFeed(ShellAuthorityStore(str(tmp_path / 'shell.db')), clock=clock)
    late = registry.create_asset(1, licence['id'], 'Late', {'renews': day(-3)})
    soon = registry.create_asset(1, licence['id'], 'Soon', {'renews': day(0)})
    registry.create_asset(1, licence['id'], 'Fine', {'renews': day(200)})
    registry.create_asset(1, licence['id'], 'Undated')
    assert [d['name'] for d in registry.due_assets()] == ['Late', 'Soon']                       # soonest first
    assert registry.post_reminders(feed, 1) == {'posted': 2, 'cleared': 0}
    assert registry.post_reminders(feed, 1) == {'posted': 2, 'cleared': 0}                      # again changes nothing
    items = {i['subject']['id']: i for i in feed.items(1)}
    assert len(items) == 2 and items[late['id']]['severity'] == 'critical' and items[soon['id']]['severity'] == 'warning'
    assert items[late['id']]['message'] == 'Late (Licence) was due 3 days ago'
    assert items[soon['id']]['message'] == 'Soon (Licence) renews today'
    assert items[soon['id']]['source'] == 'assets' and items[soon['id']]['action'] == {'open': 'asset', 'id': soon['id']}
    registry.update_asset(1, late['id'], values={'renews': day(365)})                           # renewed
    assert registry.post_reminders(feed, 1) == {'posted': 1, 'cleared': 1}
    cleared = next(i for i in feed.items(1) if i['subject']['id'] == late['id'])
    assert cleared['cleared_at'] and feed.summary(1)['open'] == 1
    assert feed.items(2) == []                                                                    # another user's feed untouched


# -- CSV export -------------------------------------------------------------------------------------------------
def rows_of(text):
    import csv
    import io
    return list(csv.reader(io.StringIO(text)))


def test_export_gives_the_data_back_in_a_file_a_spreadsheet_opens(registry, licence):
    registry.create_asset(1, licence['id'], 'Suite', {'vendor': 'Acme, Inc.', 'seats': 12, 'renews': '2027-03-01'})
    gone = registry.create_asset(1, licence['id'], 'Gone')
    registry.delete_asset(1, gone['id'])
    out = rows_of(registry.export_csv(licence['id']))
    assert out[0] == ['Asset ID', 'Name', 'Vendor', 'Product', 'Seats', 'Renews', 'Owner', 'Notes', 'Status']
    assert len(out) == 2 and out[1][1:6] == ['Suite', 'Acme, Inc.', '', '12', '2027-03-01'] and out[1][-1] in ('ok', 'due soon')
    assert len(rows_of(registry.export_csv(licence['id'], include_deleted=True))) == 3


def test_text_that_a_spreadsheet_would_run_as_a_formula_is_written_safely_and_read_back_whole(registry, licence):
    evil = '=HYPERLINK("http://x","click")'
    registry.create_asset(1, licence['id'], '+cmd', {'vendor': evil, 'notes': '@SUM(1)'})
    exported = registry.export_csv(licence['id'])
    out = rows_of(exported)[1]
    assert out[1] == "'+cmd" and out[2] == "'" + evil and out[7] == "'@SUM(1)"
    preview = registry.import_preview(licence['id'], exported, key_column='Asset ID')
    assert preview['counts'] == {'add': 0, 'update': 0, 'unchanged': 1, 'duplicate': 0, 'error': 0}   # the apostrophe is removed


def test_exporting_and_importing_the_same_file_changes_nothing(registry, stocked):
    exported = registry.export_csv(stocked['id'])
    preview = registry.import_preview(stocked['id'], exported, key_column='Asset ID')
    assert preview['counts'] == {'add': 0, 'update': 0, 'unchanged': 4, 'duplicate': 0, 'error': 0}
    assert preview['suggested_mapping']['Status'] is None and preview['suggested_mapping']['Asset ID'] == 'id'
    assert preview['date_format'] == '%Y-%m-%d' and not preview['needs_date_format_confirmation']


# -- Excel export (openpyxl) ------------------------------------------------------------------------------------
def test_the_excel_export_has_typed_cells_a_frozen_filtered_header_and_choice_lists_and_never_a_formula(registry, licence):
    import io
    import datetime
    from openpyxl import load_workbook
    registry.create_asset(1, licence['id'], '+cmd', {'vendor': '=HYPERLINK("http://x","click")', 'seats': 12, 'renews': '2027-03-01'})
    gone = registry.create_asset(1, licence['id'], 'Gone')
    registry.delete_asset(1, gone['id'])
    book = load_workbook(io.BytesIO(registry.export_xlsx(licence['id'])))
    sheet = book.active
    assert sheet.title == 'Licence' and sheet.freeze_panes == 'C2' and sheet.auto_filter.ref.startswith('A1:') and sheet.max_row == 2
    header = [c.value for c in sheet[1]]
    assert header[:3] == ['Asset ID', 'Name', 'Vendor'] and header[-1] == 'Status' and sheet['A1'].font.bold
    row = dict(zip(header, [c.value for c in sheet[2]]))
    assert row['Seats'] == 12 and isinstance(row['Renews'], datetime.datetime) and row['Renews'].date() == datetime.date(2027, 3, 1)
    assert row['Name'] == "'+cmd" and row['Vendor'] == "'=HYPERLINK(\"http://x\",\"click\")"
    assert sheet['C2'].data_type == 's'                                                          # text, not a formula
    assert sheet['B2'].data_type == 's'
    assert len(list(load_workbook(io.BytesIO(registry.export_xlsx(licence['id'], include_deleted=True))).active.rows)) == 3


def test_exporting_to_excel_and_importing_the_same_file_changes_nothing(registry, stocked):
    from pgadmin.cdeadmin.spreadsheet import read_workbook, sheet_to_csv
    book = read_workbook(registry.export_xlsx(stocked['id']))
    preview = registry.import_preview(stocked['id'], sheet_to_csv(book['sheets'][0]['rows']), key_column='Asset ID')
    assert preview['counts'] == {'add': 0, 'update': 0, 'unchanged': 4, 'duplicate': 0, 'error': 0}


def test_a_sheet_name_is_made_legal_and_the_excel_route_downloads_a_workbook(api):
    from pgadmin.cdeadmin.work_store.asset_xlsx import _sheet_name
    assert _sheet_name('A/B:[C]') == 'A_B__C_' and len(_sheet_name('x' * 80)) == 31 and _sheet_name('') == 'Assets'
    types_ = api.client.get('/cdeadmin/work/asset_types').get_json()['data']
    answer = api.client.get('/cdeadmin/work/asset_types/%s/export.xlsx' % types_[0]['id'])
    assert answer.status_code == 200 and answer.data[:2] == b'PK' and 'spreadsheetml.sheet' in answer.mimetype and '.xlsx' in answer.headers['Content-Disposition']
    assert api.client.get('/cdeadmin/work/asset_types/nope/export.xlsx').status_code == 404


# -- CSV import -------------------------------------------------------------------------------------------------
SHEET = ('Name,Vendor,Seats,Renews\r\n'
         'Alpha,Acme Corp,12,2027-01-31\r\n'      # existing: vendor and seats change
         'Echo,Echo Ltd,4,2027-05-01\r\n'          # new
         'Alpha,Acme Dup,1,2027-01-01\r\n'         # duplicate key inside the file
         'Foxtrot,Fox,many,2027-06-01\r\n'         # bad number
         'Bravo,,,\r\n'                            # existing: nothing to change, blanks do not clear
         ',Nobody,1,2027-01-01\r\n')               # no name and no key


def test_a_preview_shows_every_rows_outcome_and_writes_nothing(registry, stocked):
    t = stocked['id']
    plan = registry.import_preview(t, SHEET, key_column='Name')
    outcomes = {r['row']: r['action'] for r in plan['rows']}
    assert outcomes == {1: 'update', 2: 'add', 3: 'duplicate', 4: 'error', 5: 'unchanged', 6: 'error'}
    assert plan['counts'] == {'add': 1, 'update': 1, 'unchanged': 1, 'duplicate': 1, 'error': 2}
    by_row = {r['row']: r for r in plan['rows']}
    assert by_row[1]['changes'] == {'vendor': ['Acme', 'Acme Corp'], 'seats': [10, 12], 'renews': [day(5), '2027-01-31']}
    assert 'Same key as row 1' in by_row[3]['error'] and 'must be a plain number' in by_row[4]['error']
    assert 'key cell is empty' in by_row[6]['error']
    assert by_row[5]['changes'] == {}                                                           # a blank never clears
    assert registry.list_assets(t)['total'] == 4 and registry.get_asset(
        registry.list_assets(t, query='Alpha')['assets'][0]['id'])['values']['seats'] == 10


def test_applying_writes_one_batch_that_can_be_undone_while_nothing_it_touched_has_changed(registry, stocked):
    t = stocked['id']
    plan = registry.import_preview(t, SHEET, key_column='Name')
    done = registry.import_apply(1, t, SHEET, plan['mapping'], 'Name', plan['date_format'], plan['digest'])
    assert (done['added'], done['updated'], done['skipped'], done['unchanged']) == (1, 1, 3, 1)
    assert [n['row'] for n in done['not_imported']] == [3, 4, 6]
    assert registry.list_assets(t)['total'] == 5
    alpha = registry.list_assets(t, query='Alpha')['assets'][0]
    assert alpha['values']['seats'] == 12 and registry.history(alpha['id'])[0]['action'] == 'import'
    assert registry.history(alpha['id'])[0]['batch_id'] == done['batch_id']
    assert registry.import_batches(t)[0]['added'] == 1 and registry.import_batches(t)[0]['undone_at'] is None
    undone = registry.undo_import(1, done['batch_id'])
    assert (undone['removed'], undone['restored']) == (1, 1)
    assert registry.list_assets(t)['total'] == 4
    back = registry.get_asset(alpha['id'])
    assert back['values']['seats'] == 10 and back['values']['vendor'] == 'Acme' and registry.history(alpha['id'])[0]['action'] == 'import_undo'
    with pytest.raises(WorkStoreError, match='already undone'):
        registry.undo_import(1, done['batch_id'])


def test_an_import_cannot_be_undone_after_a_later_change_and_leaves_everything_as_it_is(registry, stocked):
    t = stocked['id']
    plan = registry.import_preview(t, SHEET, key_column='Name')
    done = registry.import_apply(1, t, SHEET, plan['mapping'], 'Name', plan['date_format'], plan['digest'])
    alpha = registry.list_assets(t, query='Alpha')['assets'][0]
    registry.update_asset(2, alpha['id'], values={'seats': 99})
    with pytest.raises(WorkStoreConflict, match='1 asset changed since the import \\(Alpha\\)'):
        registry.undo_import(1, done['batch_id'])
    assert registry.list_assets(t)['total'] == 5 and registry.get_asset(alpha['id'])['values']['seats'] == 99
    # an added asset that something now points to also blocks the undo
    echo = registry.list_assets(t, query='Echo')['assets'][0]
    registry.update_asset(2, alpha['id'], values={'seats': 12})
    cert = type_named(registry, 'Certificate')
    registry.create_asset(1, cert['id'], 'Cert', {'used_by': echo['id']})
    with pytest.raises(WorkStoreConflict, match='now points to an asset this import added|changed since'):
        registry.undo_import(1, done['batch_id'])


def test_applying_refuses_if_it_is_not_what_was_previewed(registry, stocked):
    t = stocked['id']
    plan = registry.import_preview(t, SHEET, key_column='Name')
    alpha = registry.list_assets(t, query='Alpha')['assets'][0]
    registry.update_asset(2, alpha['id'], values={'seats': 11})                                    # the assets moved on
    with pytest.raises(WorkStoreConflict, match='no longer what you previewed'):
        registry.import_apply(1, t, SHEET, plan['mapping'], 'Name', plan['date_format'], plan['digest'])
    with pytest.raises(WorkStoreConflict, match='no longer what you previewed'):
        registry.import_apply(1, t, SHEET + 'Golf,Golf,1,2027-01-01\r\n', plan['mapping'], 'Name', plan['date_format'], plan['digest'])
    with pytest.raises(WorkStoreConflict):
        registry.import_apply(1, t, SHEET, plan['mapping'], 'Name', plan['date_format'], 'bad-digest')
    assert registry.list_assets(t)['total'] == 4 and not registry.import_batches(t)


def test_with_no_key_column_every_row_is_added_and_with_an_id_key_rows_match_by_id(registry, stocked):
    t = stocked['id']
    plan = registry.import_preview(t, 'Name,Vendor\r\nAlpha,New\r\nAlpha,New\r\n')
    assert plan['counts']['add'] == 2 and plan['counts']['duplicate'] == 0                       # no key: nothing can match
    alpha = registry.list_assets(t, query='Alpha')['assets'][0]
    by_id = registry.import_preview(t, 'Asset ID,Name,Vendor\r\n%s,Alpha Renamed,Zed\r\n' % alpha['id'], key_column='Asset ID')
    row = by_id['rows'][0]
    assert row['action'] == 'update' and row['changes'] == {'vendor': ['Acme', 'Zed'], 'name': ['Alpha', 'Alpha Renamed']}


@pytest.mark.parametrize('text, mapping, key, message', [
    ('', None, None, 'is empty'), ('Name\r\n', {'Nope': 'name'}, None, 'column the file does not have'),
    ('Name,Vendor\r\nA,B\r\n', {'Name': 'name', 'Vendor': 'name'}, None, 'same field'),
    ('Name,Vendor\r\nA,B\r\n', {'Name': 'name', 'Vendor': 'nofield'}, None, 'is not a field'),
    ('Name,Vendor\r\nA,B\r\n', {'Name': None, 'Vendor': 'vendor'}, None, 'Map one column to the asset name'),
    ('Name,Vendor\r\nA,B\r\n', {'Name': 'name', 'Vendor': None}, 'Vendor', 'key column must be a column that is mapped'),
    ('Name,,\r\nA,B,C\r\n', None, None, 'needs a name for each'),
    ('x' * (5 * 1024 * 1024 + 1), None, None, 'larger than 5 MB'),
    ('Name\r\n' + 'a\r\n' * 20001, None, None, 'more than 20000 rows'),
])
def test_a_file_or_mapping_that_cannot_work_is_refused_with_the_reason(registry, licence, text, mapping, key, message):
    with pytest.raises(WorkStoreError, match=message):
        registry.import_preview(licence['id'], text, mapping, key)


def test_the_delimiter_byte_order_mark_and_duplicate_headers_are_handled(registry, licence):
    text = '﻿Name;Vendor;Vendor\r\nA;Acme;Other\r\n'
    plan = registry.import_preview(licence['id'], text)
    assert plan['delimiter'] == ';' and plan['columns'] == ['Name', 'Vendor', 'Vendor (2)']
    assert plan['suggested_mapping'] == {'Name': 'name', 'Vendor': 'vendor', 'Vendor (2)': None}
    tabbed = registry.import_preview(licence['id'], 'Name\tSeats\r\nA\t5\r\n')
    assert tabbed['delimiter'] == '\t' and tabbed['rows'][0]['values'] == {'seats': 5}


def test_a_row_with_too_many_cells_is_reported_not_guessed(registry, licence):
    plan = registry.import_preview(licence['id'], 'Name,Vendor\r\nA,B,C,D\r\nE,F\r\n')
    assert [r['action'] for r in plan['rows']] == ['error', 'add'] and 'more cells' in plan['rows'][0]['error']


def test_an_ambiguous_date_format_must_be_confirmed_and_the_chosen_one_is_used(registry, licence):
    text = 'Name,Renews\r\nA,01/02/2027\r\nB,03/04/2027\r\n'
    plan = registry.import_preview(licence['id'], text)
    assert plan['needs_date_format_confirmation'] and plan['date_format'] is None
    assert plan['date_format_candidates'] == ['%d/%m/%Y', '%m/%d/%Y']
    with pytest.raises(WorkStoreError, match='Say which date format'):
        registry.import_apply(1, licence['id'], text, plan['mapping'], None, None, plan['digest'])
    uk = registry.import_preview(licence['id'], text, date_format='%d/%m/%Y')
    us = registry.import_preview(licence['id'], text, date_format='%m/%d/%Y')
    assert uk['rows'][0]['values']['renews'] == '2027-02-01' and us['rows'][0]['values']['renews'] == '2027-01-02'
    assert not uk['needs_date_format_confirmation']
    done = registry.import_apply(1, licence['id'], text, uk['mapping'], None, '%d/%m/%Y', uk['digest'])
    assert done['added'] == 2 and registry.list_assets(licence['id'])['assets'][0]['values']['renews'] == '2027-02-01'


def test_an_unambiguous_date_format_is_detected_and_one_that_is_not_a_date_is_reported_per_row(registry, licence):
    plan = registry.import_preview(licence['id'], 'Name,Renews\r\nA,31/01/2027\r\nB,15/02/2027\r\n')
    assert plan['date_format'] == '%d/%m/%Y' and plan['date_format_candidates'] == ['%d/%m/%Y'] and plan['counts']['add'] == 2
    bad = registry.import_preview(licence['id'], 'Name,Renews\r\nA,2027-01-31\r\nB,next week\r\n', date_format='%Y-%m-%d')
    assert [r['action'] for r in bad['rows']] == ['add', 'error'] and 'is not a date in the format' in bad['rows'][1]['error']
    odd = registry.import_preview(licence['id'], 'Name,Renews\r\nA,2027-01-31\r\nB,next week\r\n')
    assert odd['needs_date_format_confirmation'] and odd['date_format_candidates'] == []


def test_importing_into_a_type_with_a_required_field_reports_rows_that_lack_it(registry):
    t = registry.create_type('Needs', [{'key': 'owner', 'label': 'Owner', 'type': 'person', 'required': True}])
    plan = registry.import_preview(t['id'], 'Name,Owner\r\nA,Ana\r\nB,\r\n')
    assert [r['action'] for r in plan['rows']] == ['add', 'error'] and 'Owner is required' in plan['rows'][1]['error']


# -- the HTTP API -----------------------------------------------------------------------------------------------
@pytest.fixture()
def api(tmp_path, clock, monkeypatch):
    """The real blueprint on a Flask app, with the login check stubbed and a signed-in user chosen per test."""
    import types
    import flask_security
    from flask import Flask
    who = types.SimpleNamespace(id=7, username='dalton', has_permission=lambda name: True)
    monkeypatch.setattr(flask_security, 'current_user', who, raising=False)
    fake = types.ModuleType('pgadmin.user_login_check')
    fake.pga_login_required = lambda function: function
    monkeypatch.setitem(sys.modules, 'pgadmin.user_login_check', fake)
    from pgadmin.cdeadmin.work_store import routes
    app = Flask('work-assets')
    app._cdeadmin_asset_registry = AssetRegistry(WorkStore(tmp_path / 'work.fdb'), clock=clock)
    routes.init_app(app)
    routes.init_app(app)                                                                           # idempotent
    return types.SimpleNamespace(app=app, client=app.test_client(), user=who, registry=app._cdeadmin_asset_registry)


def test_the_api_creates_edits_lists_and_records_who_changed_what(api):
    c = api.client
    types_ = c.get('/cdeadmin/work/asset_types').get_json()['data']
    licence = next(t for t in types_ if t['name'] == 'Licence')
    made = c.post('/cdeadmin/work/asset_types/%s/assets' % licence['id'],
                  json={'name': 'Suite', 'values': {'seats': '5', 'renews': day(10)}})
    assert made.status_code == 200
    asset = made.get_json()['data']
    assert asset['values']['seats'] == 5 and asset['status']['state'] == 'due_soon' and asset['created_by'] == 7
    api.user.id = 8
    updated = c.put('/cdeadmin/work/assets/%s' % asset['id'], json={'values': {'seats': 6}, 'expected_version': 1})
    assert updated.get_json()['data']['version'] == 2 and updated.get_json()['data']['updated_by'] == 8
    stale = c.put('/cdeadmin/work/assets/%s' % asset['id'], json={'values': {'seats': 7}, 'expected_version': 1})
    assert stale.status_code == 409 and 'changed since you read it' in stale.get_json()['errormsg'] and stale.get_json()['success'] == 0
    history = c.get('/cdeadmin/work/assets/%s/history' % asset['id']).get_json()['data']
    assert [(h['version'], h['changed_by']) for h in history] == [(2, 8), (1, 7)]
    listed = c.get('/cdeadmin/work/asset_types/%s/assets?query=suite&sort=seats&limit=10&filter.vendor=nobody' % licence['id'])
    assert listed.get_json()['data']['total'] == 0
    assert c.get('/cdeadmin/work/asset_types/%s/assets?status=due_soon' % licence['id']).get_json()['data']['total'] == 1
    restored = c.post('/cdeadmin/work/assets/%s/restore_version' % asset['id'], json={'version': 1})
    assert restored.get_json()['data']['values']['seats'] == 5
    assert c.delete('/cdeadmin/work/assets/%s' % asset['id']).get_json()['data']['deleted_at']
    assert c.post('/cdeadmin/work/assets/%s/restore' % asset['id']).get_json()['data']['deleted_at'] is None
    assert c.post('/cdeadmin/work/assets/%s/purge' % asset['id']).status_code == 400


def test_the_api_answers_a_refusal_with_a_status_and_a_reason_a_person_can_read(api):
    c = api.client
    missing = c.get('/cdeadmin/work/assets/00000000-0000-4000-8000-000000000000')
    assert missing.status_code == 404 and missing.get_json()['errormsg'] == 'That asset does not exist.'
    licence = next(t for t in c.get('/cdeadmin/work/asset_types').get_json()['data'] if t['name'] == 'Licence')
    bad = c.post('/cdeadmin/work/asset_types/%s/assets' % licence['id'], json={'name': 'X', 'values': {'seats': 'lots'}})
    assert bad.status_code == 400 and 'must be a number' in bad.get_json()['errormsg'] and bad.get_json()['code'] == 'asset_field_refused'
    assert c.get('/cdeadmin/work/asset_types/%s/assets?limit=abc' % licence['id']).status_code == 400
    assert c.post('/cdeadmin/work/asset_types', json={'name': 'licence'}).status_code == 400          # duplicate name
    assert c.post('/cdeadmin/work/asset_types', data='not json', content_type='text/plain').status_code == 400


def test_the_api_exports_a_download_and_imports_in_two_steps_with_an_undo(api):
    c = api.client
    licence = next(t for t in c.get('/cdeadmin/work/asset_types').get_json()['data'] if t['name'] == 'Licence')
    t = licence['id']
    sheet = 'Name,Vendor,Seats\r\nAlpha,Acme,3\r\nBravo,Beta,4\r\n'
    preview = c.post('/cdeadmin/work/asset_types/%s/import/preview' % t, json={'csv': sheet}).get_json()['data']
    assert preview['counts']['add'] == 2 and preview['suggested_mapping']['Name'] == 'name'
    applied = c.post('/cdeadmin/work/asset_types/%s/import/apply' % t, json={
        'csv': sheet, 'mapping': preview['mapping'], 'key_column': None, 'date_format': preview['date_format'],
        'digest': preview['digest']})
    assert applied.get_json()['data']['added'] == 2
    refused = c.post('/cdeadmin/work/asset_types/%s/import/apply' % t, json={
        'csv': sheet, 'mapping': preview['mapping'], 'digest': 'nope'})
    assert refused.status_code == 409
    exported = c.get('/cdeadmin/work/asset_types/%s/export.csv' % t)
    assert exported.status_code == 200 and exported.headers['Content-Type'].startswith('text/csv')
    assert exported.headers['Content-Disposition'] == 'attachment; filename="Licence.csv"' and exported.headers['Cache-Control'] == 'no-store'
    assert exported.data.startswith(b'\xef\xbb\xbfAsset ID,Name,Vendor') and b'Alpha' in exported.data
    batches = c.get('/cdeadmin/work/asset_types/%s/import_batches' % t).get_json()['data']
    assert len(batches) == 1 and batches[0]['imported_by'] == 7
    undone = c.post('/cdeadmin/work/import_batches/%s/undo' % batches[0]['id']).get_json()['data']
    assert undone['removed'] == 2 and c.get('/cdeadmin/work/asset_types/%s/assets' % t).get_json()['data']['total'] == 0
    assert c.get('/cdeadmin/work/asset_types/nope/export.csv').status_code == 404


def test_the_api_bulk_preview_and_apply_and_reminders_reach_the_attention_feed(api, tmp_path, monkeypatch):
    c = api.client
    licence = next(t for t in c.get('/cdeadmin/work/asset_types').get_json()['data'] if t['name'] == 'Licence')
    ids = [c.post('/cdeadmin/work/asset_types/%s/assets' % licence['id'], json={'name': n, 'values': {'renews': day(-1)}}).get_json()['data']['id']
           for n in ('A', 'B')]
    preview = c.post('/cdeadmin/work/asset_types/%s/bulk/preview' % licence['id'], json={'asset_ids': ids, 'values': {'vendor': 'Acme'}})
    assert preview.get_json()['data']['changed'] == 2
    done = c.post('/cdeadmin/work/asset_types/%s/bulk/apply' % licence['id'], json={'asset_ids': ids, 'values': {'vendor': 'Acme'}})
    assert done.get_json()['data']['applied'] is True
    due = c.get('/cdeadmin/work/assets/due').get_json()['data']
    assert [d['name'] for d in due] == ['A', 'B'] and due[0]['status']['state'] == 'expired'
    from pgadmin.cdeadmin.user_dashboard import routes as dashboard_routes
    from pgadmin.cdeadmin.user_dashboard.attention import AttentionFeed
    from pgadmin.cdeadmin.workspace.shell_authority import ShellAuthorityStore
    feed = AttentionFeed(ShellAuthorityStore(str(tmp_path / 'shell.db')))
    monkeypatch.setattr(dashboard_routes, '_feed', lambda app: feed)
    refreshed = c.post('/cdeadmin/work/assets/reminders/refresh').get_json()['data']
    assert refreshed == {'posted': 2, 'cleared': 0}
    assert sorted(i['message'] for i in feed.items(7)) == ['A (Licence) was due 1 day ago', 'B (Licence) was due 1 day ago']


def test_the_routes_are_registered_with_the_workspace():
    source = (ROOT / 'web' / 'pgadmin' / 'cdeadmin' / 'workspace' / 'service.py').read_text()
    assert 'init_work_asset_routes(app)' in source


def test_relationships_show_what_an_asset_points_to_and_what_points_to_it(registry, licence):
    server = registry.create_type('Host', [])
    host = registry.create_asset(1, server['id'], 'db-host-1')
    app = registry.create_type('App', [{'key': 'runs_on', 'label': 'Runs on', 'type': 'link_asset'},
                                       {'key': 'backup', 'label': 'Backs up to', 'type': 'link_asset'}])
    one = registry.create_asset(1, app['id'], 'Billing', {'runs_on': host['id']})
    two = registry.create_asset(1, app['id'], 'Reports', {'runs_on': host['id'], 'backup': one['id']})
    unrelated = registry.create_asset(1, app['id'], 'Alone', {})
    on_host = registry.relationships(host['id'])
    assert on_host['links'] == []
    assert [(x['label'], x['asset']['name'], x['asset']['type']) for x in on_host['linked_from']] == [
        ('Runs on', 'Billing', 'App'), ('Runs on', 'Reports', 'App')]
    assert registry.relationships(two['id'])['links'] == [
        {'field': 'runs_on', 'label': 'Runs on', 'asset': {'id': host['id'], 'name': 'db-host-1', 'type_id': server['id'], 'type': 'Host'}},
        {'field': 'backup', 'label': 'Backs up to', 'asset': {'id': one['id'], 'name': 'Billing', 'type_id': app['id'], 'type': 'App'}}]
    assert [x['asset']['name'] for x in registry.relationships(one['id'])['linked_from']] == ['Reports']
    assert registry.relationships(unrelated['id'])['links'] == [] and registry.relationships(unrelated['id'])['linked_from'] == []
    registry.delete_asset(1, two['id'])                                                                 # a deleted asset is not listed
    assert [x['asset']['name'] for x in registry.relationships(host['id'])['linked_from']] == ['Billing']
    with pytest.raises(WorkStoreNotFound):
        registry.relationships('11111111-1111-4111-8111-111111111111')


def test_the_api_serves_relationships(api):
    c = api.client
    types_ = c.get('/cdeadmin/work/asset_types').get_json()['data']
    t = next(x for x in types_ if x['name'] == 'Licence')
    made = c.post('/cdeadmin/work/asset_types/%s/assets' % t['id'], json={'name': 'Suite'}).get_json()['data']
    answer = c.get('/cdeadmin/work/assets/%s/relationships' % made['id'])
    assert answer.status_code == 200 and answer.get_json()['data'] == {'asset_id': made['id'], 'links': [], 'linked_from': []}
    assert c.get('/cdeadmin/work/assets/11111111-1111-4111-8111-111111111111/relationships').status_code == 404


def test_a_workbook_is_read_into_sheets_and_csv_for_the_same_import_steps_and_a_bad_file_is_refused(api):
    import base64
    from pgadmin.cdeadmin.spreadsheet import write_ods
    c = api.client
    licence = next(t for t in c.get('/cdeadmin/work/asset_types').get_json()['data'] if t['name'] == 'Licence')
    data = write_ods([('Empty', ['x'], []), ('Licences', ['Name', 'Vendor', 'Seats'], [['Alpha', 'Acme', 3], ['=Bravo', 'Beta', 4]])])
    answer = c.post('/cdeadmin/work/import/workbook', json={'workbook': base64.b64encode(data).decode()})
    out = answer.get_json()['data']
    assert answer.status_code == 200 and out['format'] == 'ods' and out['sheet'] == 'Empty' and [s['name'] for s in out['sheets']] == ['Empty', 'Licences']
    out = c.post('/cdeadmin/work/import/workbook', json={'workbook': base64.b64encode(data).decode(), 'sheet': 'Licences'}).get_json()['data']
    assert out['csv'].splitlines() == ['Name,Vendor,Seats', 'Alpha,Acme,3', "'=Bravo,Beta,4"]
    preview = c.post('/cdeadmin/work/asset_types/%s/import/preview' % licence['id'], json={'csv': out['csv']}).get_json()['data']
    assert preview['counts']['add'] == 2
    assert c.post('/cdeadmin/work/import/workbook', json={'workbook': base64.b64encode(data).decode(), 'sheet': 'Nope'}).status_code == 400
    for bad in ('', '!!!', base64.b64encode(b'not a zip').decode()):
        refused = c.post('/cdeadmin/work/import/workbook', json={'workbook': bad})
        assert refused.status_code == 400 and 'errormsg' in refused.get_json()
