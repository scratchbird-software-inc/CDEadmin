"""Attachments backend (docs/ATTACHMENTS.md; work queue item 11).

These tests use a real embedded Firebird design store, like the other design
store tests: run them with the Firebird runtime selected
(``eval "$(python tools/development/firebird_runtime.py --env)"``).
"""
import hashlib
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
WEB = ROOT / 'web'
if str(WEB) not in sys.path:
    sys.path.insert(0, str(WEB))

from pgadmin.cdeadmin.design_store import (  # noqa: E402
    DesignStore, DesignStoreError, DesignStoreNotFound, MAX_ATTACHMENT_BYTES,
    MAX_BLOB_BYTES,
)
from pgadmin.cdeadmin.design_store.attachments import (  # noqa: E402
    AttachmentRefused, AttachmentService, DEFAULT_DENY_EXTENSIONS,
    clean_file_name, clean_link, kind_for, program_reason, sniff_media_type,
)

PNG = b'\x89PNG\r\n\x1a\n' + b'\x00' * 32
PDF = b'%PDF-1.7\n' + b'x' * 64
HOST = ('hr.host', 'db-host-3')


@pytest.fixture()
def service(tmp_path):
    store = DesignStore(db_path=tmp_path / 'designs.fdb')
    return AttachmentService(store)


def add_png(service, **kw):
    kw.setdefault('user_id', 1)
    return service.add_file(*HOST, 'rack.png', PNG, **kw)


# ---- pure rules -------------------------------------------------------------

def test_the_two_limits_are_separate():
    assert MAX_BLOB_BYTES == 16 * 1024 * 1024
    assert MAX_ATTACHMENT_BYTES == 50 * 1024 * 1024


def test_what_the_bytes_are_beats_what_the_name_says():
    assert sniff_media_type('a.txt', PNG) == 'image/png'
    assert sniff_media_type('a.png', PDF) == 'application/pdf'
    assert sniff_media_type('manual.pdf', b'not a pdf') == 'application/pdf'
    # a picture by name only is not shown as a picture
    assert sniff_media_type('fake.png', b'hello') == 'application/octet-stream'
    assert sniff_media_type('x.svg', b'<svg onload=1>') == 'application/octet-stream'
    assert sniff_media_type('n.unknownext', b'abc') == 'application/octet-stream'


def test_kinds():
    assert kind_for('image/png') == 'image'
    assert kind_for('application/pdf') == 'document'
    assert kind_for('text/markdown') == 'document'
    assert kind_for('application/vnd.openxmlformats-officedocument.wordprocessingml.document') == 'document'
    assert kind_for('application/zip') == 'file'
    assert kind_for('application/octet-stream') == 'file'


def test_programs_are_recognised_by_name_and_by_bytes():
    assert program_reason('tool.EXE', b'x')
    assert program_reason('a.sh', b'x')
    assert program_reason('invoice.pdf.exe', b'x')
    assert program_reason('manual.pdf', PDF) is None
    assert program_reason('plain.txt', b'#!/bin/sh\necho hi')
    assert program_reason('data.bin2', b'\x7fELF\x02\x01')
    pe = b'MZ' + b'\x00' * 58 + (64).to_bytes(4, 'little') + b'PE\x00\x00'
    assert program_reason('readme.txt', pe)
    assert program_reason('mz.txt', b'MZ just text') is None
    assert 'exe' in DEFAULT_DENY_EXTENSIONS


def test_file_names_and_links_are_cleaned():
    assert clean_file_name('C:\\x\\..\\rack front.png') == 'rack front.png'
    assert clean_file_name('/etc/passwd') == 'passwd'
    for bad in ('', '..', '   ', None):
        with pytest.raises(AttachmentRefused):
            clean_file_name(bad)
    assert clean_link(' https://vendor.example.com/drivers?a=1 ') == \
        'https://vendor.example.com/drivers?a=1'
    for bad in ('javascript:alert(1)', 'ftp://x.example', 'file:///etc/passwd',
                'https://', 'https://a b.example', '//x.example', '', 5,
                'https://x.example/' + 'a' * 2100):
        with pytest.raises(AttachmentRefused):
            clean_link(bad)


def test_the_limit_can_be_lowered_not_raised(tmp_path):
    store = DesignStore(db_path=tmp_path / 'designs.fdb')
    with pytest.raises(ValueError):
        AttachmentService(store, max_bytes=MAX_ATTACHMENT_BYTES + 1)
    with pytest.raises(ValueError):
        AttachmentService(store, max_bytes=0)
    AttachmentService(store, max_bytes=1024)


# ---- adding and reading ------------------------------------------------------

def test_a_photo_a_manual_and_a_link_on_one_host(service):
    photo = add_png(service, title='Rack R12 front', note='left side',
                    taken_at='2026-12-02')
    manual = service.add_file(*HOST, 'manual.pdf', PDF, user_id=2)
    link = service.add_link(*HOST, 'https://vendor.example.com/drivers',
                            'Drivers page', user_id=2)
    assert (photo['kind'], manual['kind'], link['kind']) == (
        'image', 'document', 'link')
    assert photo['media_type'] == 'image/png'
    assert photo['size'] == len(PNG)
    assert photo['sha256'] == hashlib.sha256(PNG).hexdigest()
    assert photo['taken_at'] == '2026-12-02' and photo['note'] == 'left side'
    assert link['link_state'] == 'not_checked'
    assert link['sha256'] is None and link['url'].startswith('https://')
    listed = service.list(*HOST)
    assert [a['id'] for a in listed] == [photo['id'], manual['id'], link['id']]
    assert 'bytes' not in listed[0]
    record, data = service.read_file(photo['id'])
    assert data == PNG and record['file_name'] == 'rack.png'
    with pytest.raises(AttachmentRefused):
        service.read_file(link['id'])
    assert service.list('hr.host', 'other-host') == []


def test_the_same_bytes_are_stored_once(service):
    a = add_png(service)
    b = service.add_file('pm.asset', 'A-0412', 'label.png', PNG, user_id=1)
    assert a['sha256'] == b['sha256'] and a['id'] != b['id']
    rows = service._query('SELECT COUNT(*) AS n FROM asset_blob WHERE sha256 = ?',
                          (a['sha256'],))
    assert rows[0]['n'] == 1


def test_the_title_defaults_to_the_file_name(service):
    assert add_png(service)['title'] == 'rack.png'


def test_refusals_say_why_in_plain_words(service):
    with pytest.raises(AttachmentRefused, match='never run'):
        service.add_file(*HOST, 'setup.exe', b'x', user_id=1)
    with pytest.raises(AttachmentRefused, match='empty'):
        service.add_file(*HOST, 'a.txt', b'', user_id=1)
    with pytest.raises(AttachmentRefused, match='owner kind'):
        service.add_file('host', 'x', 'a.txt', b'x', user_id=1)
    with pytest.raises(AttachmentRefused, match='owner id'):
        service.add_file('hr.host', ' ', 'a.txt', b'x', user_id=1)
    with pytest.raises(AttachmentRefused, match='title is required'):
        service.add_link(*HOST, 'https://x.example', ' ', user_id=1)
    with pytest.raises(AttachmentRefused, match='control characters'):
        service.add_link(*HOST, 'https://x.example', 'bad\x00', user_id=1)
    with pytest.raises(AttachmentRefused, match='at most 2000'):
        service.add_link(*HOST, 'https://x.example', 'ok', note='x' * 2001,
                         user_id=1)
    assert service.list(*HOST) == []


def test_an_administrator_can_change_the_deny_list(tmp_path):
    store = DesignStore(db_path=tmp_path / 'designs.fdb')
    permissive = AttachmentService(store, deny_extensions=())
    permissive.add_file(*HOST, 'notes.sh', b'echo hi', user_id=1)
    # programs are still refused by what the bytes are
    with pytest.raises(AttachmentRefused):
        permissive.add_file(*HOST, 'notes.txt', b'\x7fELF\x02', user_id=1)


# ---- size limits -------------------------------------------------------------

def test_fifty_mib_is_accepted_and_one_more_byte_is_not(service):
    big = b'\x01' * MAX_ATTACHMENT_BYTES
    record = service.add_file(*HOST, 'big.dat', big, user_id=1)
    assert record['size'] == MAX_ATTACHMENT_BYTES
    assert service.read_file(record['id'])[1] == big
    with pytest.raises(AttachmentRefused, match='limit is 50 MiB'):
        service.add_file(*HOST, 'bigger.dat', big + b'\x02', user_id=1)


def test_the_screenshot_limit_is_not_changed_by_attachments(service):
    over = b'\x00' * (MAX_BLOB_BYTES + 1)
    with pytest.raises(DesignStoreError, match='16 MiB cap'):
        service.store.put_blob('image/png', over)
    # while an attachment of the same size is fine
    service.add_file(*HOST, 'twenty.dat', over, user_id=1)


def test_a_lower_limit_and_a_total_per_item(tmp_path):
    store = DesignStore(db_path=tmp_path / 'designs.fdb')
    limited = AttachmentService(store, max_bytes=100, max_item_bytes=150)
    limited.add_file(*HOST, 'a.dat', b'a' * 100, user_id=1)
    with pytest.raises(AttachmentRefused, match='limit is'):
        limited.add_file(*HOST, 'b.dat', b'b' * 101, user_id=1)
    with pytest.raises(AttachmentRefused, match='in all'):
        limited.add_file(*HOST, 'c.dat', b'c' * 60, user_id=1)
    limited.add_file(*HOST, 'd.dat', b'd' * 50, user_id=1)
    assert limited.usage(*HOST) == {'count': 2, 'bytes': 150}


# ---- sensitive ---------------------------------------------------------------

def test_a_sensitive_attachment_is_hidden_from_those_who_may_not_see_it(service):
    secret = add_png(service, sensitive=True)
    plain = service.add_file(*HOST, 'manual.pdf', PDF, user_id=1)
    assert [a['id'] for a in service.list(*HOST)] == [plain['id']]
    both = service.list(*HOST, can_view_sensitive=True)
    assert {a['id'] for a in both} == {secret['id'], plain['id']}
    with pytest.raises(DesignStoreNotFound):
        service.get(secret['id'])
    with pytest.raises(DesignStoreNotFound):
        service.read_file(secret['id'])
    assert service.read_file(secret['id'], can_view_sensitive=True)[1] == PNG


def test_marking_and_unmarking_is_recorded(service):
    item = add_png(service)
    service.set_sensitive(item['id'], True, user_id=2)
    service.set_sensitive(item['id'], True, user_id=2)       # no change, no event
    assert service.list(*HOST) == []
    service.set_sensitive(item['id'], False, user_id=3)
    assert [e['action'] for e in service.events(item['id'])] == [
        'added', 'marked_sensitive', 'unmarked_sensitive']
    assert len(service.list(*HOST)) == 1


# ---- replace and remove -------------------------------------------------------

def test_replacing_keeps_the_earlier_version(service):
    first = service.add_file(*HOST, 'manual.pdf', PDF, user_id=1, title='Manual')
    newer = PDF + b'v2'
    second = service.replace_file(first['id'], 'manual-v2.pdf', newer, user_id=2)
    assert second['replaces_id'] == first['id'] and second['title'] == 'Manual'
    listed = service.list(*HOST)
    assert [a['id'] for a in listed] == [second['id']]
    assert service.read_file(second['id'])[1] == newer
    versions = service.history(second['id'])
    assert [v['id'] for v in versions] == [second['id'], first['id']]
    assert service.read_file(first['id'])[1] == PDF
    with pytest.raises(AttachmentRefused, match='current version'):
        service.replace_file(first['id'], 'x.pdf', PDF, user_id=1)
    assert [e['action'] for e in service.events(second['id'])] == ['replaced']


def test_replacing_a_sensitive_file_stays_sensitive_and_a_link_cannot_be_replaced(service):
    first = service.add_file(*HOST, 'a.pdf', PDF, user_id=1, sensitive=True)
    second = service.replace_file(first['id'], 'b.pdf', PDF + b'2', user_id=1)
    assert second['sensitive'] is True
    link = service.add_link(*HOST, 'https://x.example', 'L', user_id=1)
    with pytest.raises(AttachmentRefused):
        service.replace_file(link['id'], 'a.pdf', PDF, user_id=1)


def test_the_item_total_counts_a_replacement_once(tmp_path):
    store = DesignStore(db_path=tmp_path / 'designs.fdb')
    limited = AttachmentService(store, max_item_bytes=100)
    first = limited.add_file(*HOST, 'a.dat', b'a' * 80, user_id=1)
    limited.replace_file(first['id'], 'a2.dat', b'b' * 90, user_id=1)
    assert limited.usage(*HOST) == {'count': 1, 'bytes': 90}


def test_removing_keeps_the_record_and_every_version(service):
    first = service.add_file(*HOST, 'a.pdf', PDF, user_id=1)
    second = service.replace_file(first['id'], 'b.pdf', PDF + b'2', user_id=1)
    removed = service.remove(second['id'], user_id=7)
    assert removed['removed_by'] == 7 and removed['removed_at']
    assert service.list(*HOST) == []
    assert service.usage(*HOST) == {'count': 0, 'bytes': 0}
    # the earlier version did not come back, and the record is still there
    assert service.get(first['id'])['removed_at']
    assert service.history(second['id'])[1]['id'] == first['id']
    assert 'removed' in [e['action'] for e in service.events(second['id'])]
    again = service.remove(second['id'], user_id=8)
    assert again['removed_by'] == 7                       # not changed twice


# ---- links -------------------------------------------------------------------

def test_a_link_is_never_fetched_and_a_checked_result_is_recorded(service):
    link = service.add_link(*HOST, 'https://vendor.example.com/drivers',
                            'Drivers page', user_id=1)
    assert link['link_state'] == 'not_checked' and link['link_checked_at'] is None
    checked = service.record_link_check(link['id'], 'moved', user_id=2)
    assert checked['link_state'] == 'moved' and checked['link_checked_at']
    for bad in ('not_checked', 'maybe'):
        with pytest.raises(AttachmentRefused):
            service.record_link_check(link['id'], bad, user_id=2)
    photo = add_png(service)
    with pytest.raises(AttachmentRefused, match='Only a link'):
        service.record_link_check(photo['id'], 'reachable', user_id=2)
    assert 'link_checked' in [e['action'] for e in service.events(link['id'])]


# ---- the store -----------------------------------------------------------------

def test_an_older_store_gains_the_larger_limit_and_keeps_its_data(tmp_path):
    path = tmp_path / 'designs.fdb'
    store = DesignStore(db_path=path)
    kept = store.put_blob('image/png', PNG)
    # make it look like a version 4 store: the unnamed 16 MiB check
    conn = store._connect()
    try:
        conn.execute('ALTER TABLE asset_blob DROP CONSTRAINT ck_asset_blob_size')
        conn.execute('ALTER TABLE asset_blob ADD CHECK (size >= 0 AND size <= 16777216)')
        conn.commit()
        with pytest.raises(Exception):
            conn.execute(
                "INSERT INTO asset_blob (sha256, media_type, bytes, size, created_at) "
                "VALUES ('x', 'a/b', ?, 20000000, 'now')", (b'x',))
        conn.rollback()
    finally:
        conn.close()
    reopened = AttachmentService(DesignStore(db_path=path))
    big = b'\x02' * (20 * 1024 * 1024)
    assert reopened.add_file(*HOST, 'twenty.dat', big, user_id=1)['size'] == len(big)
    assert reopened.store.get_blob(kept['sha256'])['bytes'] == PNG
    # opening again changes nothing
    AttachmentService(DesignStore(db_path=path)).list(*HOST)
