##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Sending a report: the review, the send, the log (docs/REPORTING.md section 8, RP-D7, RP-D12, RP-D15, RP-D25, RP-D26, RP-D31).

**Nothing leaves by itself.** Generating is not sending. A send is a separate act with its own permission (``report.send``), and the outward channels are off
until an administrator switches them on (``CDEADMIN_REPORT_EMAIL_ENABLED``, ``CDEADMIN_REPORT_FOLDER_ENABLED``: both off by default).

**The review (``preview``)** says exactly what a send would do and refuses what it must: the report is DRAFT, or APPROVED when it names approvers; no
conflict is unresolved and no prompted field needed to send is empty; every recipient is checked against the delivery profile's allow-list (the approved
addresses and domains the administrator set) and a blocked one is listed with its reason; every sensitive part is listed as included or left out; the
files are rendered and listed with their size and checksum. A blocked recipient is never skipped silently: the send goes only after the person removes it
by an explicit choice (RP-D31). The review returns a **digest** of everything it showed.

**The send (``send``)** takes that digest and refuses if anything changed since the review (what was reviewed is what is sent), is **idempotent** by a request
key (the same key never sends twice), writes the files or submits the mail, and records the outcome. An outcome that cannot be confirmed (the mail server may
have taken the message) is recorded ``outcome_unknown`` and **never retried automatically**; the person confirms it later (``confirm``). Every send is logged
with who, when, what and to whom; the log holds the addresses and file names and never the report's text.

Formats: PDF, DOCX and ODT are attached; HTML is the mail body (and a file for a folder); Markdown is attached; the numbers of the tables are XLSX or a CSV zip.
"""

from __future__ import annotations

import hashlib
import json
import re
import smtplib
import ssl
import uuid
from datetime import datetime, timedelta
from email.message import EmailMessage
from email.utils import make_msgid, parseaddr
from pathlib import Path
from typing import Any, Callable

from pgadmin.cdeadmin.design_store.identifiers import uuid7

from ..report_engine import write_csv_zip, write_docx, write_html, write_markdown, write_odt, write_pdf, write_xlsx
from .store import ReportStoreError, ReportStoreForbidden, ReportStoreNotFound, _stamp, _user

FORMATS = {
    'pdf': ('application/pdf', 'pdf'),
    'docx': ('application/vnd.openxmlformats-officedocument.wordprocessingml.document', 'docx'),
    'odt': ('application/vnd.oasis.opendocument.text', 'odt'),
    'md': ('text/markdown', 'md'),
    'html': ('text/html', 'html'),
    'xlsx': ('application/vnd.openxmlformats-officedocument.spreadsheetml.sheet', 'xlsx'),
    'csv': ('application/zip', 'csv.zip'),
}
DEFAULT_FORMATS = ('pdf',)
MAX_BYTES = 50 * 1024 * 1024
MAX_RECIPIENTS = 50
_ADDRESS = re.compile(r'^[^\s@<>,;"\\]+@[^\s@<>,;"\\]+\.[^\s@<>,;"\\]+$|^[^\s@<>,;"\\]+@localhost$')
_SAFE_NAME = re.compile(r'[^A-Za-z0-9._-]+')


class MailError(Exception):
    def __init__(self, message: str, *, outcome_unknown: bool):
        super().__init__(message)
        self.outcome_unknown = outcome_unknown


class SmtpMailer:
    """Submit one message over authenticated, encrypted SMTP (the delivery profile requires it). Whatever fails before the server has accepted a login is a plain
    failure; once the message is being handed over, a failure is an unknown outcome."""

    def __init__(self, smtp_factory=None, smtp_ssl_factory=None):
        self.smtp_factory = smtp_factory or smtplib.SMTP
        self.smtp_ssl_factory = smtp_ssl_factory or smtplib.SMTP_SSL

    def send(self, profile: dict, message: EmailMessage, envelope: list[str]) -> dict:
        submitted = False
        try:
            factory = self.smtp_ssl_factory if profile['use_ssl'] else self.smtp_factory
            arguments = {'host': profile['host'], 'port': profile['port'], 'timeout': profile['timeout_seconds']}
            if profile['use_ssl']:
                arguments['context'] = ssl.create_default_context()
            with factory(**arguments) as client:
                if profile['use_starttls']:
                    client.starttls(context=ssl.create_default_context())
                client.login(profile['username'], profile['password'])
                submitted = True
                refused = client.send_message(message, from_addr=profile['sender'], to_addrs=envelope)
            if refused:
                raise MailError('the mail server refused one or more recipients', outcome_unknown=True)
        except MailError:
            raise
        except Exception as error:  # noqa: BLE001 - class only: a driver message can quote an address or a credential
            raise MailError('the mail could not be sent (%s)' % type(error).__name__, outcome_unknown=submitted) from None
        return {'message_id': message.get('Message-ID')}


def _address(value: Any) -> str | None:
    if not isinstance(value, str):
        return None
    value = value.strip()
    display, address = parseaddr(value)
    if display or address != value or not _ADDRESS.match(value) or len(value) > 320:
        return None
    return value.casefold()


class ReportSender:
    def __init__(self, reports, profiles=None, *, email_enabled: bool = False, folder_enabled: bool = False, folder_root: str | None = None,
                 mailer: SmtpMailer | None = None, clock: Callable[[], datetime] | None = None, journal: Callable[[int, dict], None] | None = None):
        self.reports, self.store = reports, reports.store
        self.approved = ApprovedRecipients(reports.store)
        self.profiles = profiles
        self.email_enabled, self.folder_enabled = bool(email_enabled), bool(folder_enabled)
        self.folder_root = Path(folder_root) if folder_root else None
        self.mailer = mailer or SmtpMailer()
        self._clock = clock or reports._clock
        self.journal = journal

    # -- what is offered ---------------------------------------------------------------------------------------------------------------------------------------------
    def options(self) -> dict[str, Any]:
        profiles = []
        if self.profiles is not None:
            for item in self.profiles.catalog()['profiles']:
                if item.get('kind') == 'smtp':
                    profile = self.profiles.get(item['profile_id'])
                    profiles.append({'profile_id': item['profile_id'], 'allowed_domains': list(profile['allowed_domains']), 'allowed_recipients': len(profile['allowed_recipients'])})
        return {'email': {'enabled': self.email_enabled and bool(profiles), 'profiles': profiles,
                          'reason': None if self.email_enabled and profiles else ('Outward e-mail is switched off on this server (CDEADMIN_REPORT_EMAIL_ENABLED).'
                                                                                  if not self.email_enabled else 'No SMTP delivery profile is configured.')},
                'folder': {'enabled': self.folder_enabled and self.folder_root is not None,
                           'reason': None if self.folder_enabled and self.folder_root is not None else
                           ('Saving to a folder is switched off on this server (CDEADMIN_REPORT_FOLDER_ENABLED).' if not self.folder_enabled
                            else 'No report folder is configured (CDEADMIN_REPORT_FOLDER_ROOT).')},
                'formats': {k: {'media_type': v[0], 'extension': v[1]} for k, v in FORMATS.items()}}

    # -- files ---------------------------------------------------------------------------------------------------------------------------------------------------------------
    def render(self, report_id: str, formats: list[str], include_sensitive: bool) -> list[dict[str, Any]]:
        document, report = self.reports.document(report_id)
        template = report['template']
        base = _SAFE_NAME.sub('_', '%s-v%d' % (report['name'], report['version'])).strip('._-') or 'report'
        files = []
        for fmt in formats:
            if fmt == 'pdf':
                data = write_pdf(document, include_sensitive, template=template)
            elif fmt == 'docx':
                data = write_docx(document, include_sensitive, template=template)
            elif fmt == 'odt':
                data = write_odt(document, include_sensitive, template=template)
            elif fmt == 'md':
                data = write_markdown(document, include_sensitive).text.encode('utf-8')
            elif fmt == 'html':
                data = write_html(document, include_sensitive).encode('utf-8')
            elif fmt == 'xlsx':
                data = write_xlsx(document, include_sensitive)
            else:
                data = write_csv_zip(document, include_sensitive)
            files.append({'format': fmt, 'filename': '%s.%s' % (base, FORMATS[fmt][1]), 'media_type': FORMATS[fmt][0], 'data': data, 'bytes': len(data),
                          'sha256': hashlib.sha256(data).hexdigest()})
        return files

    # -- the review --------------------------------------------------------------------------------------------------------------------------------------------------
    def _check_request(self, request: dict) -> dict:
        if not isinstance(request, dict):
            raise ReportStoreError('The request is not valid.')
        channel = request.get('channel')
        if channel not in ('email', 'folder'):
            raise ReportStoreError('Choose how to send: email or folder.')
        formats = request.get('formats') or list(DEFAULT_FORMATS)
        if not isinstance(formats, list) or not formats or len(set(formats)) != len(formats) or any(f not in FORMATS for f in formats):
            raise ReportStoreError('Formats are chosen from: %s.' % ', '.join(FORMATS))
        out = {'channel': channel, 'formats': sorted(formats), 'include_sensitive': bool(request.get('include_sensitive')),
               'subject': str(request.get('subject') or '').strip(), 'body': str(request.get('body') or '').strip()}
        if len(out['subject']) > 200 or '\n' in out['subject'] or '\r' in out['subject']:
            raise ReportStoreError('A subject is one line of at most 200 characters.')
        if len(out['body']) > 16384:
            raise ReportStoreError('A message is at most 16384 characters.')
        for field in ('to', 'cc', 'bcc'):
            items = request.get(field) or []
            if not isinstance(items, list) or len(items) > MAX_RECIPIENTS:
                raise ReportStoreError('%s is a list of at most %d addresses.' % (field.upper(), MAX_RECIPIENTS))
            out[field] = [str(i).strip() for i in items]
        out['groups'] = [str(g) for g in (request.get('groups') or [])]
        out['profile_id'] = str(request.get('profile_id') or '')
        out['folder'] = str(request.get('folder') or '').strip().strip('/')
        return out

    def _recipients(self, req: dict, profile: dict | None) -> dict[str, Any]:
        groups = RecipientGroups(self.store)
        to = list(req['to'])
        unknown_groups = []
        for name in req['groups']:
            found = groups.get_by_name(name)
            if found is None:
                unknown_groups.append(name)
            else:
                to.extend(found['addresses'])
        checked: dict[str, list[dict]] = {'to': [], 'cc': [], 'bcc': []}
        approved = self.approved.get()
        seen: set[str] = set()
        for field, items in (('to', to), ('cc', req['cc']), ('bcc', req['bcc'])):
            for raw in items:
                address = _address(raw)
                if address is None:
                    checked[field].append({'address': str(raw)[:80], 'ok': False, 'reason': 'This is not a valid address.'})
                    continue
                if address in seen:
                    checked[field].append({'address': address, 'ok': False, 'reason': 'This address is listed twice.'})
                    continue
                seen.add(address)
                domain = address.rsplit('@', 1)[1]
                allowed = profile is not None and (address in profile['allowed_recipients'] or domain in profile['allowed_domains'] or approved['addresses'].count(address)
                                                   or approved['domains'].count(domain))
                checked[field].append({'address': address, 'ok': allowed, 'reason': None if allowed else 'The domain %s is not an approved recipient domain.' % domain})
        return {'checked': checked, 'unknown_groups': unknown_groups}

    def preview(self, report_id: str, request: dict) -> dict[str, Any]:
        """What a send would do, exactly, and whether it may. Nothing is sent or written."""
        req = self._check_request(request)
        report = self.reports.get(report_id)
        problems: list[str] = []
        if report['status'] not in ('DRAFT', 'APPROVED'):
            problems.append('Mark the report as a draft before sending it.' if report['status'] == 'WIP' else 'A report awaiting sign-off is sent after it is approved.')
        if report['signoff'] and report['status'] != 'APPROVED':
            problems.append('This report names approvers: it is sent only when every approver has signed it off.')
        if report['conflicts']:
            problems.append('Resolve the %d conflict(s) between your edits and the newly generated text first.' % report['conflicts'])
        from . import generate as gen
        unfilled = gen.unfilled_prompts(report['parts'])
        if unfilled:
            problems.append('Fill the %d prompted field(s) that are needed before sending.' % len(unfilled))
        sensitive = gen.sensitive_parts(report['parts'])
        gaps = [p for p in report['parts'] if p['kind'] == 'gap']
        profile, recipients, channel_reason = None, {'checked': {'to': [], 'cc': [], 'bcc': []}, 'unknown_groups': []}, None
        if req['channel'] == 'email':
            options = self.options()['email']
            if not options['enabled']:
                channel_reason = options['reason']
            else:
                try:
                    profile = self.profiles.get(req['profile_id'] or options['profiles'][0]['profile_id'])
                except Exception:  # noqa: BLE001
                    channel_reason = 'That delivery profile is not available.'
                if profile is not None and profile['kind'] != 'smtp':
                    profile, channel_reason = None, 'That delivery profile is not for e-mail.'
            recipients = self._recipients(req, profile)
            flat = [r for items in recipients['checked'].values() for r in items]
            if not recipients['checked']['to']:
                problems.append('Choose at least one recipient.')
            if recipients['unknown_groups']:
                problems.append('There is no recipient group named %s.' % ', '.join(recipients['unknown_groups']))
            blocked = [r for r in flat if not r['ok']]
            if blocked:
                problems.append('%d recipient(s) are blocked. Remove them to send to the others; nothing is sent to some and not others without that choice.' % len(blocked))
        else:
            options = self.options()['folder']
            if not options['enabled']:
                channel_reason = options['reason']
            blocked = []
            if req['folder'] and not self._safe_folder(req['folder']):
                problems.append('The folder name must be a plain name or a path of plain names inside the report folder.')
        if channel_reason:
            problems.append(channel_reason)
        if sensitive and req['include_sensitive'] and not (request.get('confirm_sensitive') is True):
            problems.append('This report has %d sensitive part(s). Confirm that they are included, or leave them out.' % len(sensitive))
        files: list[dict] = []
        if report['status'] in ('DRAFT', 'APPROVED') and not report['conflicts']:
            files = self.render(report_id, req['formats'], req['include_sensitive'])
            if sum(f['bytes'] for f in files) > min(MAX_BYTES, (profile or {}).get('max_bytes') or MAX_BYTES):
                problems.append('The files are larger than the limit for this channel.')
        digest = hashlib.sha256(json.dumps({'report': report_id, 'revision': report['revision'], 'version': report['version'], 'request': {k: v for k, v in req.items()},
                                             'files': [f['sha256'] for f in files], 'confirm_sensitive': bool(request.get('confirm_sensitive'))},
                                            sort_keys=True).encode()).hexdigest()
        return {'ok': not problems, 'problems': problems, 'channel': req['channel'], 'formats': req['formats'], 'recipients': recipients['checked'],
                'blocked': [r for items in recipients['checked'].values() for r in items if not r['ok']], 'sensitive': [dict(s, included=req['include_sensitive']) for s in sensitive],
                'gaps': len(gaps), 'mixed': report['mixed'], 'unfilled_prompts': len(unfilled), 'subject': req['subject'] or report['name'], 'body': req['body'],
                'files': [{k: v for k, v in f.items() if k != 'data'} for f in files], 'digest': digest, 'report': {'id': report_id, 'name': report['name'], 'version': report['version'],
                                                                                                                      'revision': report['revision'], 'status': report['status']}}

    # -- the send ------------------------------------------------------------------------------------------------------------------------------------------------------------
    def _safe_folder(self, sub: str) -> Path | None:
        if self.folder_root is None:
            return None
        if not sub:
            return self.folder_root
        parts = sub.split('/')
        if any(p in ('', '.', '..') or p.startswith('.') or _SAFE_NAME.sub('', p) != p for p in parts):
            return None
        target = self.folder_root.joinpath(*parts)
        return target if self.folder_root.resolve() in target.resolve().parents or target.resolve() == self.folder_root.resolve() else None

    def send(self, user_id, report_id: str, request: dict, *, can_send: bool, request_key: str | None = None) -> dict[str, Any]:
        user_id = _user(user_id)
        if not can_send:
            raise ReportStoreForbidden('Sending a report needs the permission to send reports (report.send).')
        key = request_key or (request or {}).get('request_key')
        if not isinstance(key, str) or not re.fullmatch(r'[A-Za-z0-9._-]{8,80}', key):
            raise ReportStoreError('A send carries a request key (8 to 80 letters, digits, dots, dashes or underscores) so it cannot happen twice.')
        previous = self._logged(key)
        if previous is not None:
            if previous['report_id'] != report_id:
                raise ReportStoreError('That request key was used for another report.')
            return dict(previous, replayed=True)
        review = self.preview(report_id, request)
        if not review['ok']:
            raise ReportStoreError(review['problems'][0])
        if request.get('digest') != review['digest']:
            raise ReportStoreError('What you reviewed has changed (the report, the recipients or the files). Review it again before sending.')
        req = self._check_request(request)
        files = self.render(report_id, req['formats'], req['include_sensitive'])
        report = self.reports.get(report_id)
        detail: dict[str, Any] = {'channel': req['channel'], 'report_name': report['name'], 'report_version': report['version'], 'template_version': report['template_version'],
                                  'formats': req['formats'], 'files': [{'name': f['filename'], 'bytes': f['bytes'], 'sha256': f['sha256']} for f in files],
                                  'include_sensitive': req['include_sensitive'], 'sensitive_parts': [s['key'] for s in review['sensitive']] if req['include_sensitive'] else [],
                                  'data_as_of': report['as_of'], 'subject': review['subject']}
        outcome = 'delivered'
        if req['channel'] == 'email':
            profile = self.profiles.get(req['profile_id'] or self.options()['email']['profiles'][0]['profile_id'])
            addrs = {f: [r['address'] for r in review['recipients'][f]] for f in ('to', 'cc', 'bcc')}
            detail.update(profile_id=req['profile_id'] or profile.get('profile_id'), to=addrs['to'], cc=addrs['cc'], bcc=addrs['bcc'])
            message = self._message(profile, review, files, addrs)
            try:
                detail['message_id'] = self.mailer.send(profile, message, addrs['to'] + addrs['cc'] + addrs['bcc']).get('message_id')
            except MailError as error:
                outcome = 'outcome_unknown' if error.outcome_unknown else 'failed'
                detail['error'] = str(error)
        else:
            written = self._write_folder(req, files, report)
            detail['folder_files'] = written
            if written is None:
                outcome, detail['error'] = 'failed', 'the files could not be written to the report folder'
        send_id = uuid7()

        def write(conn):
            conn.execute('INSERT INTO report_send (id, report_id, report_version, sent_at, sent_by, channel, outcome, request_key, detail_json) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)',
                         (send_id, report_id, report['version'], _stamp(self._clock()), user_id, req['channel'], outcome, key, json.dumps(detail, sort_keys=True)))
            self.reports._event(conn, report_id, user_id, 'send', report['status'], report['status'], report['version'], '%s: %s' % (req['channel'], outcome))
        self.store._run(write, write=True)
        if self.journal is not None:
            try:
                self.journal(user_id, {'state': {'delivered': 'delivered', 'failed': 'failed', 'outcome_unknown': 'outcome_unknown'}[outcome], 'channel': req['channel'],
                                        'format': ','.join(req['formats']), 'occurrence_id': send_id})
            except Exception:  # noqa: BLE001 - the journal never breaks a send
                pass
        return self._logged(key)

    def _message(self, profile, review, files, addrs) -> EmailMessage:
        message = EmailMessage()
        message['From'] = profile['sender']
        message['To'] = ', '.join(addrs['to'])
        if addrs['cc']:
            message['Cc'] = ', '.join(addrs['cc'])
        message['Subject'] = review['subject']
        message['Message-ID'] = make_msgid(domain='cdeadmin.local')
        text = review['body'] or 'ScratchBird Studio attached the report "%s".' % review['report']['name']
        message.set_content(text)
        for f in files:                                                       # the HTML body first: an alternative cannot be added after an attachment
            if f['format'] == 'html':
                message.add_alternative(f['data'].decode('utf-8'), subtype='html')
        for f in files:
            if f['format'] != 'html':
                maintype, subtype = f['media_type'].split('/', 1)
                message.add_attachment(f['data'], maintype=maintype, subtype=subtype, filename=f['filename'])
        return message

    def _write_folder(self, req, files, report):
        target = self._safe_folder(req['folder'])
        if target is None:
            return None
        try:
            target.mkdir(parents=True, exist_ok=True)
            names = []
            date = self._clock().strftime('%Y-%m-%d')
            for f in files:
                stem = _SAFE_NAME.sub('_', '%s-%s-v%d' % (report['template']['name'], date, report['version'])).strip('._-') or 'report'
                ext = FORMATS[f['format']][1]
                path, n = target / ('%s.%s' % (stem, ext)), 1
                while True:
                    try:
                        with open(path, 'xb') as handle:                      # exclusive create: an existing file is never overwritten
                            handle.write(f['data'])
                        break
                    except FileExistsError:
                        n += 1
                        path = target / ('%s-%d.%s' % (stem, n, ext))
                names.append(path.name)
            return names
        except OSError:
            return None

    # -- the log -----------------------------------------------------------------------------------------------------------------------------------------------------------
    @staticmethod
    def _present(row) -> dict[str, Any]:
        detail = json.loads(row['detail_json'])
        return {'id': row['id'], 'report_id': row['report_id'], 'report_version': row['report_version'], 'sent_at': row['sent_at'], 'sent_by': row['sent_by'],
                'channel': row['channel'], 'outcome': row['outcome'], 'request_key': row['request_key'], 'detail': detail}

    def _logged(self, key: str) -> dict | None:
        def read(conn):
            row = conn.execute('SELECT * FROM report_send WHERE request_key = ?', (key,)).fetchone()
            return None if row is None else self._present(row)
        return self.store._run(read)

    def log(self, report_id: str | None = None) -> list[dict[str, Any]]:
        def read(conn):
            if report_id:
                self.reports._row(conn, report_id)
            sql = 'SELECT * FROM report_send' + (' WHERE report_id = ?' if report_id else '') + ' ORDER BY sent_at DESC, id DESC'
            return [self._present(r) for r in conn.execute(sql, (report_id,) if report_id else ()).fetchall()]
        return self.store._run(read)

    def confirm(self, user_id, send_id: str, delivered: bool, *, can_send: bool) -> dict[str, Any]:
        """The person says what happened to a send whose outcome was unknown (RP-D15). It is recorded, never acted on: nothing is sent again."""
        user_id = _user(user_id)
        if not can_send:
            raise ReportStoreForbidden('Confirming a send needs the permission to send reports (report.send).')

        def write(conn):
            row = conn.execute('SELECT * FROM report_send WHERE id = ?', (send_id,)).fetchone()
            if row is None:
                raise ReportStoreNotFound('That send does not exist.')
            if row['outcome'] != 'outcome_unknown':
                raise ReportStoreError('Only a send whose outcome was unknown is confirmed.')
            detail = json.loads(row['detail_json'])
            detail['confirmed_by'], detail['confirmed_at'] = user_id, _stamp(self._clock())
            outcome = 'confirmed_delivered' if delivered else 'confirmed_not_delivered'
            conn.execute('UPDATE report_send SET outcome = ?, detail_json = ? WHERE id = ?', (outcome, json.dumps(detail, sort_keys=True), send_id))
            self.reports._event(conn, row['report_id'], user_id, 'confirm', None, None, row['report_version'], outcome)
        self.store._run(write, write=True)
        return self._present(self.store._run(lambda c: c.execute('SELECT * FROM report_send WHERE id = ?', (send_id,)).fetchone()))

    def purge_log(self, *, log_days: int = 365) -> int:
        """Remove send-log rows older than the retention (a year by default, RP decision 5); the sent report itself is kept by its own retention."""
        cutoff = _stamp(self._clock().replace(microsecond=0) - timedelta(days=log_days))

        def write(conn):
            return conn.execute('DELETE FROM report_send WHERE sent_at < ?', (cutoff,)).rowcount or 0
        return self.store._run(write, write=True)


class ApprovedRecipients:
    """Recipient domains and addresses an administrator approved (RP-D7, RP-D12, ``report.recipients.approve``), added to what the SMTP profile already allows. A recipient
    is never accepted because someone typed it: it is on the profile's list or on this one."""
    KEY = 'approved_recipients'

    def __init__(self, store):
        self.store = store

    def get(self) -> dict[str, list[str]]:
        def read(conn):
            row = conn.execute('SELECT setting_value FROM report_setting WHERE setting_key = ?', (self.KEY,)).fetchone()
            data = json.loads(row[0]) if row else {}
            return {'domains': list(data.get('domains', [])), 'addresses': list(data.get('addresses', []))}
        return self.store._run(read)

    def _save(self, data) -> dict:
        def write(conn):
            text = json.dumps({'domains': sorted(data['domains']), 'addresses': sorted(data['addresses'])})
            if conn.execute('SELECT 1 FROM report_setting WHERE setting_key = ?', (self.KEY,)).fetchone():
                conn.execute('UPDATE report_setting SET setting_value = ? WHERE setting_key = ?', (text, self.KEY))
            else:
                conn.execute('INSERT INTO report_setting (setting_key, setting_value) VALUES (?, ?)', (self.KEY, text))
        self.store._run(write, write=True)
        return self.get()

    @staticmethod
    def _clean(kind: str, value) -> str:
        if kind == 'address':
            found = _address(value)
            if found is None:
                raise ReportStoreError('That is not a valid e-mail address.')
            return found
        if kind == 'domain':
            text = str(value or '').strip().casefold()
            if not re.fullmatch(r'[a-z0-9]([a-z0-9-]*[a-z0-9])?(\.[a-z0-9]([a-z0-9-]*[a-z0-9])?)+', text) or len(text) > 253:
                raise ReportStoreError('That is not a valid domain name (for example example.org).')
            return text
        raise ReportStoreError('Approve a domain or an address.')

    def add(self, kind: str, value) -> dict:
        data, item = self.get(), self._clean(kind, value)
        key = 'domains' if kind == 'domain' else 'addresses'
        if item not in data[key]:
            if len(data['domains']) + len(data['addresses']) >= 500:
                raise ReportStoreError('At most 500 approved recipients.')
            data[key].append(item)
        return self._save(data)

    def remove(self, kind: str, value) -> dict:
        data, item = self.get(), self._clean(kind, value)
        key = 'domains' if kind == 'domain' else 'addresses'
        if item not in data[key]:
            raise ReportStoreNotFound('That recipient is not on the approved list.')
        data[key].remove(item)
        return self._save(data)


class RecipientGroups:
    """Named groups of addresses (RP-D25); a group is expanded when a send is reviewed, and each address is checked like any other."""

    def __init__(self, store):
        self.store = store

    @staticmethod
    def _present(row) -> dict[str, Any]:
        return {'id': row['id'], 'name': row['name'], 'owner_id': row['owner_id'], 'addresses': json.loads(row['addresses']), 'updated_at': row['updated_at']}

    def list(self) -> list[dict]:
        return self.store._run(lambda c: [self._present(r) for r in c.execute('SELECT * FROM report_group ORDER BY name_key').fetchall()])

    def get_by_name(self, name: str) -> dict | None:
        def read(conn):
            row = conn.execute('SELECT * FROM report_group WHERE name_key = ?', (str(name).casefold(),)).fetchone()
            return None if row is None else self._present(row)
        return self.store._run(read)

    def save(self, user_id, name: str, addresses: list) -> dict[str, Any]:
        user_id = _user(user_id)
        if not isinstance(name, str) or not name.strip() or len(name) > 80 or '\n' in name:
            raise ReportStoreError('A group name is one line of at most 80 characters.')
        if not isinstance(addresses, list) or len(addresses) > 200:
            raise ReportStoreError('A group holds up to 200 addresses.')
        cleaned = []
        for raw in addresses:
            address = _address(raw)
            if address is None:
                raise ReportStoreError('A group holds valid e-mail addresses.')
            if address not in cleaned:
                cleaned.append(address)

        def write(conn):
            now = _stamp()
            row = conn.execute('SELECT id FROM report_group WHERE name_key = ?', (name.strip().casefold(),)).fetchone()
            if row is None:
                conn.execute('INSERT INTO report_group (id, name, name_key, owner_id, addresses, updated_at) VALUES (?, ?, ?, ?, ?, ?)',
                             (uuid7(), name.strip(), name.strip().casefold(), user_id, json.dumps(cleaned), now))
            else:
                conn.execute('UPDATE report_group SET name = ?, addresses = ?, updated_at = ? WHERE id = ?', (name.strip(), json.dumps(cleaned), now, row['id']))
        self.store._run(write, write=True)
        return self.get_by_name(name)

    def delete(self, name: str) -> dict[str, Any]:
        found = self.get_by_name(name)
        if found is None:
            raise ReportStoreNotFound('That group does not exist.')
        self.store._run(lambda c: c.execute('DELETE FROM report_group WHERE id = ?', (found['id'],)), write=True)
        return {'deleted': found['name']}
