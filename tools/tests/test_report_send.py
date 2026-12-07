"""Reviewing and sending a report (docs/REPORTING.md section 8, RP-D7, RP-D12, RP-D15, RP-D26, RP-D31): the review says exactly what would happen and refuses what it
must, the send happens once, and an unknown outcome is never retried. Real embedded Firebird store; a fake SMTP server; real files in a temporary folder."""
import copy
import io
import sys
import zipfile
from datetime import datetime, timedelta, timezone
from email import message_from_bytes
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
for entry in (str(ROOT / 'web'), str(ROOT / 'tools/tests')):
    if entry not in sys.path:
        sys.path.insert(0, entry)

from pgadmin.cdeadmin.report_delivery import DeliveryProfileRegistry  # noqa: E402
from pgadmin.cdeadmin.report_templates.reports import Reports  # noqa: E402
from pgadmin.cdeadmin.report_templates.send import MailError, RecipientGroups, ReportSender, SmtpMailer  # noqa: E402
from pgadmin.cdeadmin.report_templates.store import ReportStoreError, ReportStoreForbidden, ReportStoreNotFound, ReportTemplates  # noqa: E402
from test_report_templates import template as raw_template  # noqa: E402

PROFILE = {'kind': 'smtp', 'host': 'mail.example.test', 'port': 465, 'username': 'robin', 'password': 'not-for-the-log', 'sender': 'reports@example.test', 'use_ssl': True,
           'allowed_domains': ['example.test'], 'allowed_recipients': ['partner@other.test'], 'max_bytes': 8 * 1024 * 1024}


class Clock:
    def __init__(self):
        self.now = datetime(2026, 12, 6, 9, 0, tzinfo=timezone.utc)

    def __call__(self):
        self.now += timedelta(minutes=1)
        return self.now


class FakeSmtp:
    sent, fail_at = [], None

    def __init__(self, **arguments):
        FakeSmtp.arguments = arguments

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def login(self, user, password):
        if FakeSmtp.fail_at == 'login':
            raise OSError('connection refused for ' + user)
        FakeSmtp.logged_in = (user, password)

    def starttls(self, **k):
        pass

    def send_message(self, message, from_addr=None, to_addrs=None):
        if FakeSmtp.fail_at == 'send':
            raise OSError('connection reset after DATA')
        FakeSmtp.sent.append((message, from_addr, list(to_addrs)))
        return {'refused@example.test': (550, b'no')} if FakeSmtp.fail_at == 'refuse' else {}


@pytest.fixture()
def world(tmp_path):
    FakeSmtp.sent, FakeSmtp.fail_at = [], None
    store = ReportTemplates(tmp_path / 'reports.fdb', clock=Clock())
    reports = Reports(store)
    t = raw_template()
    for b in t['blocks']:
        if b['type'] == 'sign_off':
            b['approvers'] = [{'name': 'Ann', 'role': 'Head'}]
    made = store.create(7, 'Estate summary', t)
    registry = DeliveryProfileRegistry({'mail': PROFILE})
    journal = []
    sender = ReportSender(reports, registry, email_enabled=True, folder_enabled=True, folder_root=str(tmp_path / 'out'), mailer=SmtpMailer(smtp_ssl_factory=FakeSmtp),
                          journal=lambda user, presented: journal.append((user, presented)))
    return store, reports, made, sender, journal, tmp_path


def make_report(world, approved=True, answer='Forty minutes.'):
    store, reports, made, sender, _j, _p = world
    report = reports.generate(7, made['id'], {'period': 'Last week', 'owner': 'Ann'}, lambda s: (_ for _ in ()).throw(AssertionError('sample only')), author='dalton')
    prompt = next(p for p in report['parts'] if p['kind'] == 'prompt')
    d = reports.set_status(7, report['id'], 'DRAFT', report['revision'])
    d = reports.edit_part(7, report['id'], d['revision'], prompt['key'], {'text': answer})
    if not approved:
        return d
    p = reports.set_status(7, report['id'], 'PENDING', d['revision'])
    return reports.sign(8, report['id'], p['revision'], 'approve', can_sign=True, username='ann')


def request(**over):
    base = {'channel': 'email', 'formats': ['pdf', 'docx'], 'to': ['ann@example.test'], 'cc': ['partner@other.test'], 'subject': 'Estate summary', 'body': 'See attached.'}
    base.update(over)
    return base


def test_the_options_say_what_is_switched_on_and_why_not_when_it_is_off(world):
    _s, reports, _m, sender, _j, tmp = world
    o = sender.options()
    assert o['email']['enabled'] and o['email']['profiles'] == [{'profile_id': 'mail', 'allowed_domains': ['example.test'], 'allowed_recipients': 1}]
    assert o['folder']['enabled'] and set(o['formats']) == {'pdf', 'docx', 'odt', 'md', 'html', 'xlsx', 'csv'}
    off = ReportSender(reports, DeliveryProfileRegistry({}), email_enabled=False, folder_enabled=False)
    assert off.options()['email'] == {'enabled': False, 'profiles': [], 'reason': 'Outward e-mail is switched off on this server (CDEADMIN_REPORT_EMAIL_ENABLED).'}
    assert 'switched off' in off.options()['folder']['reason']
    no_profile = ReportSender(reports, DeliveryProfileRegistry({}), email_enabled=True, folder_enabled=True)
    assert no_profile.options()['email']['reason'] == 'No SMTP delivery profile is configured.' and 'No report folder' in no_profile.options()['folder']['reason']


def test_the_review_lists_the_recipients_files_and_digest_and_refuses_what_is_not_ready(world):
    _s, reports, _m, sender, _j, _t = world
    wip = reports.generate(7, world[2]['id'], {'period': 'Last week'}, lambda s: None)
    assert sender.preview(wip['id'], request())['problems'][0] == 'Mark the report as a draft before sending it.'
    draft = make_report(world, approved=False)
    review = sender.preview(draft['id'], request())
    assert review['ok'] is False and 'names approvers' in review['problems'][0]                 # the template names Ann: sent only when she signed it off
    ready = make_report(world)
    review = sender.preview(ready['id'], request())
    assert review['ok'] is True and review['problems'] == [] and review['blocked'] == [] and review['report']['status'] == 'APPROVED'
    assert [f['filename'] for f in review['files']] == [f['filename'] for f in review['files']] and {f['format'] for f in review['files']} == {'pdf', 'docx'}
    assert all(f['bytes'] > 1000 and len(f['sha256']) == 64 and 'data' not in f for f in review['files']) and review['subject'] == 'Estate summary'
    assert [r['address'] for r in review['recipients']['to']] == ['ann@example.test'] and review['recipients']['cc'][0]['ok'] is True
    assert review['digest'] == sender.preview(ready['id'], request())['digest']                    # the same review is the same digest
    assert review['digest'] != sender.preview(ready['id'], request(formats=['pdf']))['digest']


def test_a_blocked_recipient_stops_the_send_and_is_listed_with_its_reason_until_removed_by_choice(world):
    _s, _r, _m, sender, _j, _t = world
    ready = make_report(world)
    review = sender.preview(ready['id'], request(to=['ann@example.test', 'bob@elsewhere.test', 'not an address', 'ann@example.test']))
    assert review['ok'] is False
    reasons = {b['address']: b['reason'] for b in review['blocked']}
    assert reasons == {'bob@elsewhere.test': 'The domain elsewhere.test is not an approved recipient domain.', 'not an address': 'This is not a valid address.',
                       'ann@example.test': 'This address is listed twice.'}
    assert any('blocked' in p and 'nothing is sent to some and not others' in p for p in review['problems'])
    with pytest.raises(ReportStoreError, match='blocked'):
        sender.send(7, ready['id'], dict(request(to=['ann@example.test', 'bob@elsewhere.test']), digest=review['digest']), can_send=True, request_key='key-blocked-1')
    assert FakeSmtp.sent == []
    removed = sender.preview(ready['id'], request(to=['ann@example.test']))
    assert removed['ok'] is True


def test_a_send_needs_the_permission_a_request_key_and_the_digest_of_what_was_reviewed(world):
    _s, _r, _m, sender, _j, _t = world
    ready = make_report(world)
    review = sender.preview(ready['id'], request())
    with pytest.raises(ReportStoreForbidden, match='report.send'):
        sender.send(7, ready['id'], dict(request(), digest=review['digest']), can_send=False, request_key='key-perm-0001')
    with pytest.raises(ReportStoreError, match='request key'):
        sender.send(7, ready['id'], dict(request(), digest=review['digest']), can_send=True)
    with pytest.raises(ReportStoreError, match='reviewed has changed'):
        sender.send(7, ready['id'], dict(request(), digest='0' * 64), can_send=True, request_key='key-digest-001')
    with pytest.raises(ReportStoreError, match='reviewed has changed'):
        sender.send(7, ready['id'], dict(request(to=['ann@example.test', 'bo@example.test']), digest=review['digest']), can_send=True, request_key='key-digest-002')
    assert FakeSmtp.sent == []


def test_an_email_is_sent_once_with_the_attachments_the_recipients_and_a_log_that_never_holds_the_text(world):
    _s, reports, _m, sender, journal, _t = world
    ready = make_report(world)
    review = sender.preview(ready['id'], request(bcc=['audit@example.test']))
    sent = sender.send(7, ready['id'], dict(request(bcc=['audit@example.test']), digest=review['digest']), can_send=True, request_key='key-send-0001')
    assert sent['outcome'] == 'delivered' and sent['detail']['to'] == ['ann@example.test'] and sent['detail']['bcc'] == ['audit@example.test']
    message, from_addr, envelope = FakeSmtp.sent[0]
    assert from_addr == 'reports@example.test' and envelope == ['ann@example.test', 'partner@other.test', 'audit@example.test']
    assert message['To'] == 'ann@example.test' and message['Cc'] == 'partner@other.test' and message['Bcc'] is None and message['Subject'] == 'Estate summary'
    parsed = message_from_bytes(message.as_bytes())
    names = sorted(p.get_filename() for p in parsed.walk() if p.get_filename())
    assert [n.rsplit('.', 1)[1] for n in names] == ['docx', 'pdf'] and all(n.startswith('Estate_summary') and '-v1.' in n for n in names)
    pdf = next(p for p in parsed.walk() if (p.get_filename() or '').endswith('.pdf')).get_payload(decode=True)
    assert pdf.startswith(b'%PDF-') and FakeSmtp.logged_in == ('robin', 'not-for-the-log')
    log = sender.log(ready['id'])
    assert len(log) == 1 and log[0]['id'] == sent['id'] and log[0]['detail']['files'][0]['sha256'] and 'Forty minutes' not in str(log) and 'not-for-the-log' not in str(log)
    assert journal == [(7, {'state': 'delivered', 'channel': 'email', 'format': 'docx,pdf', 'occurrence_id': sent['id']})]
    again = sender.send(7, ready['id'], dict(request(bcc=['audit@example.test']), digest=review['digest']), can_send=True, request_key='key-send-0001')
    assert again['replayed'] is True and again['id'] == sent['id'] and len(FakeSmtp.sent) == 1          # the same key never sends twice
    assert [e['action'] for e in reports.events(ready['id'])][0] == 'send'
    with pytest.raises(ReportStoreError, match='another report'):
        sender.send(7, make_report(world)['id'], dict(request(), digest=review['digest']), can_send=True, request_key='key-send-0001')


def test_html_is_the_mail_body_markdown_and_spreadsheets_are_attached_and_a_report_that_was_sent_is_kept(world):
    _s, reports, _m, sender, _j, _t = world
    ready = make_report(world)
    req = request(formats=['html', 'md', 'xlsx', 'csv'])
    review = sender.preview(ready['id'], req)
    sender.send(7, ready['id'], dict(req, digest=review['digest']), can_send=True, request_key='key-formats-01')
    parsed = message_from_bytes(FakeSmtp.sent[0][0].as_bytes())
    html = next(p for p in parsed.walk() if p.get_content_type() == 'text/html').get_payload(decode=True).decode()
    assert '<h1>' in html and 'Forty minutes.' in html
    names = sorted(p.get_filename() for p in parsed.walk() if p.get_filename())
    assert sorted(n.rsplit('.', 1)[1] for n in names) == ['md', 'xlsx', 'zip']
    csv_zip = next(p for p in parsed.walk() if (p.get_filename() or '').endswith('.zip')).get_payload(decode=True)
    assert zipfile.ZipFile(io.BytesIO(csv_zip)).namelist()[0].endswith('.csv')
    with pytest.raises(ReportStoreForbidden, match='not deleted'):
        reports.delete(7, ready['id'], reports.get(ready['id'])['revision'])


def test_a_failed_login_is_a_failure_and_a_failure_after_submission_is_an_unknown_outcome_that_is_never_retried_and_can_be_confirmed(world):
    _s, _r, _m, sender, _j, _t = world
    ready = make_report(world)
    review = sender.preview(ready['id'], request())
    FakeSmtp.fail_at = 'login'
    failed = sender.send(7, ready['id'], dict(request(), digest=review['digest']), can_send=True, request_key='key-fail-00001')
    assert failed['outcome'] == 'failed' and 'OSError' in failed['detail']['error'] and 'robin' not in failed['detail']['error'] and FakeSmtp.sent == []
    FakeSmtp.fail_at = 'send'
    unknown = sender.send(7, ready['id'], dict(request(), digest=review['digest']), can_send=True, request_key='key-unknown-01')
    assert unknown['outcome'] == 'outcome_unknown' and 'connection reset' not in unknown['detail']['error']
    FakeSmtp.fail_at = None
    again = sender.send(7, ready['id'], dict(request(), digest=review['digest']), can_send=True, request_key='key-unknown-01')
    assert again['replayed'] is True and FakeSmtp.sent == []                                 # never retried automatically
    with pytest.raises(ReportStoreError, match='Only a send whose outcome was unknown'):
        sender.confirm(7, failed['id'], True, can_send=True)
    with pytest.raises(ReportStoreForbidden):
        sender.confirm(7, unknown['id'], True, can_send=False)
    done = sender.confirm(7, unknown['id'], False, can_send=True)
    assert done['outcome'] == 'confirmed_not_delivered' and done['detail']['confirmed_by'] == 7
    with pytest.raises(ReportStoreError, match='Only a send'):
        sender.confirm(7, unknown['id'], True, can_send=True)
    with pytest.raises(ReportStoreNotFound):
        sender.confirm(7, 'nope', True, can_send=True)
    FakeSmtp.fail_at = 'refuse'
    refused = sender.send(7, ready['id'], dict(request(), digest=review['digest']), can_send=True, request_key='key-refuse-001')
    assert refused['outcome'] == 'outcome_unknown'


def test_sensitive_parts_are_listed_and_left_out_unless_the_person_includes_and_confirms_them(world):
    store, reports, _m, sender, _j, _t = world
    t = raw_template()
    t['blocks'][1]['sensitive'] = True
    for b in t['blocks']:
        if b['type'] == 'sign_off':
            b['approvers'] = [{'name': 'Ann', 'role': 'Head'}]
    made = store.create(7, 'Sensitive one', t)
    r = reports.generate(7, made['id'], {'period': 'Last week', 'owner': 'Ann'}, lambda s: None)
    d = reports.set_status(7, r['id'], 'DRAFT', r['revision'])
    d = reports.edit_part(7, r['id'], d['revision'], next(p for p in d['parts'] if p['kind'] == 'prompt')['key'], {'text': 'x'})
    p = reports.set_status(7, r['id'], 'PENDING', d['revision'])
    r = reports.sign(8, r['id'], p['revision'], 'approve', can_sign=True)
    left_out = sender.preview(r['id'], request(formats=['md']))
    assert left_out['ok'] and left_out['sensitive'] == [{'key': r['parts'][1]['key'], 'kind': 'paragraph', 'included': False}]
    included = sender.preview(r['id'], request(formats=['md'], include_sensitive=True))
    assert included['ok'] is False and 'sensitive part' in included['problems'][0]
    confirmed = sender.preview(r['id'], request(formats=['md'], include_sensitive=True, confirm_sensitive=True))
    assert confirmed['ok'] and confirmed['sensitive'][0]['included'] is True and confirmed['digest'] != left_out['digest']
    sender.send(7, r['id'], dict(request(formats=['md'], include_sensitive=True, confirm_sensitive=True), digest=confirmed['digest']), can_send=True, request_key='key-sens-00001')
    sent = sender.log(r['id'])[0]
    assert sent['detail']['include_sensitive'] is True and sent['detail']['sensitive_parts'] == [r['parts'][1]['key']]


def test_unfilled_needed_prompts_and_conflicts_block_a_send(world):
    store, reports, made, sender, _j, _t = world
    # the template has no unfilled needed prompt once answered; build one that is needed and empty
    t = raw_template()
    for b in t['blocks']:
        if b['type'] == 'sign_off':
            b['approvers'] = []
    t['blocks'] = [b for b in t['blocks'] if b['type'] != 'sign_off']
    needed = store.create(7, 'Needs the answer', t)
    r = reports.generate(7, needed['id'], {'period': 'Last week', 'owner': 'Ann'}, lambda s: None)
    d = reports.set_status(7, r['id'], 'DRAFT', r['revision'])
    review = sender.preview(d['id'], request())
    assert review['ok'] is False and review['unfilled_prompts'] == 1 and any('prompted field' in p for p in review['problems'])
    answered = reports.edit_part(7, r['id'], d['revision'], next(p for p in d['parts'] if p['kind'] == 'prompt')['key'], {'text': 'Done'})
    assert sender.preview(answered['id'], request())['ok'] is True                           # no approvers named: a draft may be sent once it is ready
    changed = reports.edit_part(7, r['id'], answered['revision'], answered['parts'][0]['key'], {'text': 'Mine'})
    from pgadmin.cdeadmin.report_templates import generate as g
    # a conflict (an edit under changed generated text) also blocks a send
    parts = copy.deepcopy(changed['parts'])
    parts[0]['conflict'] = {'mine': parts[0]['edited'], 'new': parts[0]['generated']}
    store._run(lambda c: c.execute('UPDATE report SET parts_json = ? WHERE id = ?', (__import__('json').dumps(parts), r['id'])), write=True)
    blocked = sender.preview(r['id'], request())
    assert blocked['ok'] is False and 'Resolve the 1 conflict' in ' '.join(blocked['problems']) and blocked['files'] == []


def test_saving_to_a_folder_never_overwrites_names_files_by_template_date_and_version_and_refuses_unsafe_paths(world):
    _s, _r, _m, sender, _j, tmp = world
    ready = make_report(world)
    req = {'channel': 'folder', 'formats': ['pdf', 'md'], 'folder': 'finance/q4'}
    review = sender.preview(ready['id'], req)
    assert review['ok'] and review['blocked'] == []
    first = sender.send(7, ready['id'], dict(req, digest=review['digest']), can_send=True, request_key='key-folder-001')
    assert first['outcome'] == 'delivered' and first['detail']['folder_files'] == ['Estate_summary-2026-12-06-v1.md', 'Estate_summary-2026-12-06-v1.pdf']
    second = sender.send(7, ready['id'], dict(req, digest=review['digest']), can_send=True, request_key='key-folder-002')
    assert second['detail']['folder_files'] == ['Estate_summary-2026-12-06-v1-2.md', 'Estate_summary-2026-12-06-v1-2.pdf']
    assert sorted(p.name for p in (tmp / 'out' / 'finance' / 'q4').iterdir()) == sorted(first['detail']['folder_files'] + second['detail']['folder_files'])
    assert (tmp / 'out' / 'finance' / 'q4' / first['detail']['folder_files'][1]).read_bytes().startswith(b'%PDF-')
    for bad in ('../escape', 'a/../b', '.hidden', 'sp ace', 'a//b', '..', 'a/./b'):
        assert sender.preview(ready['id'], dict(req, folder=bad))['ok'] is False, bad
    assert not (tmp / 'escape').exists()


def test_recipient_groups_are_named_checked_and_expanded_in_the_review(world):
    store, _r, _m, sender, _j, _t = world
    groups = RecipientGroups(store)
    saved = groups.save(7, 'Management', ['Ann@Example.test', 'bo@example.test', 'ann@example.test'])
    assert saved['addresses'] == ['ann@example.test', 'bo@example.test'] and [g['name'] for g in groups.list()] == ['Management']
    assert groups.save(7, 'management', ['cy@example.test'])['addresses'] == ['cy@example.test'] and len(groups.list()) == 1
    for bad in ('', 'a\nb', 'x' * 81):
        with pytest.raises(ReportStoreError):
            groups.save(7, bad, [])
    with pytest.raises(ReportStoreError, match='valid e-mail'):
        groups.save(7, 'Bad', ['nope'])
    ready = make_report(world)
    review = sender.preview(ready['id'], request(to=[], groups=['Management', 'Ghosts']))
    assert [r['address'] for r in review['recipients']['to']] == ['cy@example.test'] and 'no recipient group named Ghosts' in ' '.join(review['problems'])
    assert groups.delete('Management') == {'deleted': 'management'}
    with pytest.raises(ReportStoreNotFound):
        groups.delete('Management')


def test_the_send_log_can_be_purged_by_age_and_the_smtp_mailer_reports_class_names_only(world):
    store, _r, _m, sender, _j, _t = world
    ready = make_report(world)
    review = sender.preview(ready['id'], request())
    sender.send(7, ready['id'], dict(request(), digest=review['digest']), can_send=True, request_key='key-purge-0001')
    assert sender.purge_log(log_days=365) == 0 and len(sender.log()) == 1
    assert sender.purge_log(log_days=0) == 1 and sender.log() == []
    class Bad:
        def __init__(self, **k):
            raise OSError('secret host detail')
    with pytest.raises(MailError) as caught:
        SmtpMailer(smtp_ssl_factory=Bad).send(PROFILE | {'use_ssl': True, 'use_starttls': False, 'timeout_seconds': 5}, None, [])
    assert 'OSError' in str(caught.value) and 'secret' not in str(caught.value) and caught.value.outcome_unknown is False


def test_an_administrator_approved_domain_or_address_is_accepted_beside_the_profile_list_and_nothing_typed_is(world):
    from pgadmin.cdeadmin.report_templates.send import ApprovedRecipients
    store, _r, _m, sender, _j, _t = world
    ready = make_report(world)
    assert sender.preview(ready['id'], request(to=['bob@elsewhere.test']))['ok'] is False
    approved = ApprovedRecipients(store)
    assert approved.add('domain', ' Elsewhere.Test ') == {'domains': ['elsewhere.test'], 'addresses': []}
    assert sender.preview(ready['id'], request(to=['bob@elsewhere.test'], cc=[]))['ok'] is True
    assert sender.preview(ready['id'], request(to=['bob@other.test']))['ok'] is False
    approved.add('address', 'Cy@Other.test')
    assert sender.preview(ready['id'], request(to=['cy@other.test'], cc=[]))['ok'] is True and approved.get()['addresses'] == ['cy@other.test']
    for kind, value in (('domain', 'nodot'), ('domain', 'a b.test'), ('address', 'nope'), ('colour', 'x')):
        with pytest.raises(ReportStoreError):
            approved.add(kind, value)
    assert approved.remove('domain', 'elsewhere.test')['domains'] == []
    with pytest.raises(ReportStoreNotFound):
        approved.remove('domain', 'elsewhere.test')
    assert sender.preview(ready['id'], request(to=['bob@elsewhere.test']))['ok'] is False
