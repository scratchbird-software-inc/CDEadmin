"""Delivery through real channels to local receivers (docs/ANALYTICS_MODULE.md AN-DLV-04, AN-DLV-05, phase 6 exit criterion).

The report delivery service, the SMTP and S3 adapters and the webhook channel here are the production code.  What is local is the other end: an SMTP
server (implicit TLS, AUTH), an S3-style HTTPS store and a signed-webhook HTTPS receiver, all on 127.0.0.1 with a throw-away certificate made for
this test.  Two test seams are used and nothing else: the adapters' injected connection factories (to trust that certificate) and the webhook
channel's own ``resolver`` and ``transport`` constructor arguments (a test double resolves the allow-listed name to a public-looking address and
connects to the local port).  ``public_address`` and the host allow-list are untouched, and one test proves the production channel still refuses a
loopback receiver.  Nothing reads ~/.cdeadmin and no real SMTP or S3 profile is used.
"""
import base64
import datetime
import hashlib
import hmac
import http.client
import http.server
import json
import os
import socket
import socketserver
import ssl
import threading
import uuid

import pytest
import test_cdeadmin_relational_providers  # noqa: F401

pytest.importorskip('sqlalchemy_firebird', reason='needs the sqlalchemy-firebird dialect (requirements.txt)')
pytest.importorskip('boto3')
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from pgadmin.model import EndpointProfile, Role, User, db
from pgadmin.cdeadmin.config_store.baseline import create_baseline
from pgadmin.cdeadmin.config_store.firebird_dialect import config_store_url
from pgadmin.cdeadmin.config_store.seed import seed_baseline
from pgadmin.cdeadmin.bi.webhook import PinnedHTTPSTransport, WebhookChannel
from pgadmin.cdeadmin.bi_jobs.access import SessionDirectory
from pgadmin.cdeadmin.bi_jobs.delivery import JobDeliveryService
from pgadmin.cdeadmin.bi_jobs.service import BIJobService
from pgadmin.cdeadmin.report_delivery.service import ReportDeliveryService, S3DeliveryAdapter, SMTPDeliveryAdapter
from test_bi_job_delivery import CONN, COLUMNS, DS, EXPORT, ROWS, Clock, alert, due, make_job, subscription
from test_cdeadmin_report_delivery import MemoryRepository

SECRET = 'a-long-webhook-secret-for-tests'
WEBHOOK_HOST = 'hooks.example.test'
PUBLIC_LOOKING = '93.184.216.34'


# -- a throw-away certificate and the three receivers --------------------------------------------------------------------------------------
@pytest.fixture(scope='module')
def tls(tmp_path_factory):
    folder = tmp_path_factory.mktemp('bijobtls')
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, 'localhost')])
    now = datetime.datetime.now(datetime.timezone.utc)
    import ipaddress
    cert = (x509.CertificateBuilder().subject_name(name).issuer_name(name).public_key(key.public_key()).serial_number(x509.random_serial_number())
            .not_valid_before(now - datetime.timedelta(minutes=5)).not_valid_after(now + datetime.timedelta(days=1))
            .add_extension(x509.SubjectAlternativeName([x509.DNSName('localhost'), x509.DNSName(WEBHOOK_HOST),
                                                        x509.IPAddress(ipaddress.ip_address('127.0.0.1'))]), critical=False)
            .add_extension(x509.BasicConstraints(ca=True, path_length=None), critical=True).sign(key, hashes.SHA256()))
    cert_file, key_file = folder / 'cert.pem', folder / 'key.pem'
    cert_file.write_bytes(cert.public_bytes(serialization.Encoding.PEM))
    key_file.write_bytes(key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.TraditionalOpenSSL, serialization.NoEncryption()))
    return str(cert_file), str(key_file)


def server_context(tls):
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.load_cert_chain(*tls)
    return context


def client_context(tls):
    return ssl.create_default_context(cafile=tls[0])


class SmtpSink:
    """An SMTP server with implicit TLS and AUTH that keeps the messages it is given."""

    def __init__(self, tls, user='mailer', password='mailer-password'):
        self.messages, self.auth = [], (user, password)
        sink = self

        class Handler(socketserver.StreamRequestHandler):
            def handle(self):
                def say(line):
                    self.wfile.write(line.encode() + b'\r\n')
                    self.wfile.flush()
                say('220 sink ready')
                mail_from, rcpt, authed = None, [], False
                while True:
                    line = self.rfile.readline().decode(errors='replace').rstrip('\r\n')
                    if not line:
                        return
                    verb = line.split(' ', 1)[0].upper()
                    if verb == 'EHLO':
                        say('250-sink')
                        say('250 AUTH PLAIN')
                    elif verb == 'AUTH':
                        _, mech, *rest = line.split(' ')
                        decoded = base64.b64decode(rest[0]).split(b'\0') if rest else []
                        authed = len(decoded) == 3 and (decoded[1].decode(), decoded[2].decode()) == sink.auth
                        say('235 ok' if authed else '535 bad credentials')
                    elif verb == 'MAIL':
                        mail_from = line.split(':', 1)[1].strip('<> ')
                        say('250 ok')
                    elif verb == 'RCPT':
                        rcpt.append(line.split(':', 1)[1].strip('<> '))
                        say('250 ok')
                    elif verb == 'DATA':
                        say('354 go')
                        body = []
                        while True:
                            part = self.rfile.readline()
                            if part in (b'.\r\n', b''):
                                break
                            body.append(part[1:] if part.startswith(b'..') else part)
                        if authed:
                            sink.messages.append({'from': mail_from, 'to': list(rcpt), 'data': b''.join(body)})
                        say('250 queued' if authed else '530 authentication required')
                        rcpt = []
                    elif verb == 'QUIT':
                        say('221 bye')
                        return
                    else:
                        say('250 ok')

        class Server(socketserver.ThreadingTCPServer):
            allow_reuse_address = True
            daemon_threads = True

            def get_request(self_inner):  # noqa: N805
                raw, address = super().get_request()
                return server_context(tls).wrap_socket(raw, server_side=True), address

        self.server = Server(('127.0.0.1', 0), Handler)
        self.port = self.server.server_address[1]
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def close(self):
        self.server.shutdown()
        self.server.server_close()


class HttpsSink:
    """An HTTPS receiver: records every request; ``status`` decides the answer (a store answers PUT with an ETag)."""

    def __init__(self, tls, status=200):
        self.requests, self.status = [], status
        sink = self

        class Handler(http.server.BaseHTTPRequestHandler):
            protocol_version = 'HTTP/1.1'

            def log_message(self, *args):
                pass

            def _take(self):
                length = int(self.headers.get('Content-Length') or 0)
                body = self.rfile.read(length) if length else b''
                if 'aws-chunked' in (self.headers.get('Content-Encoding') or '') or self.headers.get('x-amz-content-sha256', '').startswith('STREAMING'):
                    body = self._unchunk(body)
                sink.requests.append({'method': self.command, 'path': self.path, 'headers': dict(self.headers.items()), 'body': body})
                self.send_response(sink.status)
                self.send_header('ETag', '"' + hashlib.md5(body).hexdigest() + '"')
                self.send_header('Content-Length', '0')
                self.end_headers()

            @staticmethod
            def _unchunk(raw):
                out, rest = b'', raw
                while rest:
                    head, _, rest = rest.partition(b'\r\n')
                    size = int(head.split(b';')[0], 16)
                    if size == 0:
                        break
                    out, rest = out + rest[:size], rest[size + 2:]
                return out
            do_PUT = do_POST = _take

        self.server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        self.server.socket = server_context(tls).wrap_socket(self.server.socket, server_side=True)
        self.port = self.server.server_address[1]
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def close(self):
        self.server.shutdown()
        self.server.server_close()


class LocalTransport(PinnedHTTPSTransport):
    """The production transport, except that the pinned (public-looking) address is swapped for the local receiver and the test certificate is trusted."""

    def __init__(self, tls, port):
        self.context, self.port = client_context(tls), port

    def post(self, *, address, port, host, target, headers, body, timeout):
        context, local = self.context, self.port

        class Local(http.client.HTTPSConnection):
            def connect(self_inner):  # noqa: N805
                self_inner.sock = context.wrap_socket(socket.create_connection(('127.0.0.1', local), timeout), server_hostname=host)
        connection = Local(host, port, timeout=timeout, context=context)
        try:
            connection.request('POST', target, body=body, headers=headers)
            response = connection.getresponse()
            response.read(4096)
            return response.status
        finally:
            connection.close()


# -- the system under test ---------------------------------------------------------------------------------------------------------------------
@pytest.fixture(scope='module')
def folder(tmp_path_factory):
    return tmp_path_factory.mktemp('bijobchannels')


@pytest.fixture()
def live(folder, tls, monkeypatch):
    smtp, hook, store = SmtpSink(tls), HttpsSink(tls), HttpsSink(tls)
    ca = tls[0]
    monkeypatch.setenv('AWS_CA_BUNDLE', ca)
    monkeypatch.setenv('AWS_EC2_METADATA_DISABLED', 'true')

    def trusting_ssl(host, port, timeout, context):
        import smtplib
        return smtplib.SMTP_SSL(host=host, port=port, timeout=timeout, context=client_context(tls))

    def session(_profile_name):
        import boto3
        return boto3.Session(aws_access_key_id='test-key', aws_secret_access_key='test-secret', region_name='us-east-1')
    profiles = {
        'smtp-main': {'kind': 'smtp', 'host': '127.0.0.1', 'port': smtp.port, 'username': 'mailer', 'password': 'mailer-password', 'sender': 'robin@example.test',
                      'use_ssl': True, 'allowed_recipients': ['owner@x.co', 'ann@x.co'], 'allowed_domains': ['partner.example']},
        's3-main': {'kind': 's3', 'bucket': 'reports', 'prefix': 'jobs', 'endpoint_url': f'https://127.0.0.1:{store.port}', 'region_name': 'us-east-1',
                    'server_side_encryption': 'AES256', 'allowed_formats': ['csv', 'json']},
    }
    reports = ReportDeliveryService(profiles=profiles, repository=MemoryRepository(), adapters={
        'smtp': SMTPDeliveryAdapter(smtp_ssl_factory=trusting_ssl), 's3': S3DeliveryAdapter(session_factory=session)})
    channel = WebhookChannel({WEBHOOK_HOST: {'secret': SECRET, 'port': 443, 'key_id': 'k1'}},
                             resolver=lambda host, port, type=None: [(socket.AF_INET, socket.SOCK_STREAM, 6, '', (PUBLIC_LOOKING, port))],
                             transport=LocalTransport(tls, hook.port), timeout=5)
    eng = create_engine(config_store_url(folder / f'cfg-{uuid.uuid4().hex[:8]}.fdb'))
    create_baseline(eng, db.metadata)
    s = Session(eng)
    seed_baseline(s, schema_version=68, email='a@b.co', password_hash='x')
    s.commit()
    team = Role(name='team', description='')
    s.add(team)
    users = {}
    for name in ('owner', 'ann'):
        u = User(email=f'{name}@x.co', username=name, password='x', active=True, auth_source=f'src-{name}')
        s.add(u)
        users[name] = u
    s.commit()
    for u in users.values():
        u.roles.append(team)
    endpoint = str(uuid.uuid4())
    values = {c.name: 'x' for c in EndpointProfile.__table__.columns if not (c.nullable or c.default is not None or c.primary_key)}
    s.add(EndpointProfile(**dict(values, id=endpoint, endpoint_mode='legacy_native')))
    s.commit()
    ids = {k: v.id for k, v in users.items()}
    service = BIJobService(s)
    state = {'rows': [list(r) for r in ROWS]}
    clock = Clock()
    delivery = JobDeliveryService(
        s, service, service.access, SessionDirectory(s),
        lambda user_id: (lambda job, ds, limit: {'columns': list(COLUMNS), 'rows': [list(r) for r in state['rows']], 'stale': False, 'state': 'fresh'}),
        delivery=reports, webhook=channel, clock=clock, external={'domains': ['partner.example', 'blocked.example']})
    yield delivery, service, ids, state, clock, endpoint, smtp, hook, store, channel, reports
    smtp.close()
    hook.close()
    store.close()
    s.close()
    eng.dispose()
    import gc
    gc.collect()


def switched_on(delivery, ids, jid, definition):
    made = delivery.create(ids['owner'], jid, definition)
    delivery.set_switch(ids['owner'], made['id'], True)
    return made['id']


def parse_mail(raw):
    import email
    from email import policy
    return email.message_from_bytes(raw, policy=policy.default)


# -- email --------------------------------------------------------------------------------------------------------------------------------------------
def test_a_subscription_is_mailed_over_tls_with_the_policy_applied_attachment(live):
    delivery, service, ids, state, clock, endpoint, smtp, *_ = live
    jid = make_job(service, ids['owner'])
    sub = subscription(endpoint_id=endpoint, channels=[{'type': 'email', 'profile_id': 'smtp-main', 'recipients': [{'type': 'self'}, {'type': 'email', 'address': 'p@partner.example'}]}])
    delivery_id = switched_on(delivery, ids, jid, sub)
    assert due(delivery, clock, ids['owner'], delivery_id) == 1
    assert len(smtp.messages) == 2                                              # one message per recipient
    by_to = {m['to'][0]: parse_mail(m['data']) for m in smtp.messages}
    assert set(by_to) == {'owner@x.co', 'p@partner.example'}
    mail = by_to['owner@x.co']
    assert mail['From'] == 'robin@example.test' and mail['Subject'] == 'Daily'
    attachment = next(mail.iter_attachments())
    assert attachment.get_filename() == 'Sales-Orders.csv' and attachment.get_content_type() == 'text/csv'
    text = attachment.get_content().decode() if isinstance(attachment.get_content(), bytes) else attachment.get_content()
    assert text.splitlines()[0] == 'order_id,amount,region' and '1,60,EMEA' in text and 's1' not in text      # the hidden column never left
    event = delivery.history(ids['owner'], delivery_id)[0]
    assert event['outcome'] == 'sent' and {d['state'] for d in event['deliveries']} == {'delivered'}


def test_a_recipient_the_smtp_profile_does_not_allow_is_a_failed_delivery_and_the_others_still_go(live):
    """The job's allow-list admits blocked.example, the SMTP profile does not: that one fails with a code, and the allowed recipient is still mailed."""
    delivery, service, ids, state, clock, endpoint, smtp, *_ = live
    jid = make_job(service, ids['owner'])
    sub = subscription(endpoint_id=endpoint, channels=[{'type': 'email', 'profile_id': 'smtp-main', 'recipients': [{'type': 'self'}, {'type': 'email', 'address': 'b@blocked.example'}]}])
    delivery_id = switched_on(delivery, ids, jid, sub)
    due(delivery, clock, ids['owner'], delivery_id)
    assert [m['to'][0] for m in smtp.messages] == ['owner@x.co']
    event = delivery.history(ids['owner'], delivery_id)[0]
    states = {d['target']: (d['state'], d['code']) for d in event['deliveries']}
    assert states['user:%d' % ids['owner']] == ('delivered', None)
    assert states['email:blocked.example'] == ('failed', 'ReportDeliveryError') and event['error_class'] == 'delivery_failed'


# -- object storage -----------------------------------------------------------------------------------------------------------------------------------
def test_a_subscription_is_put_into_object_storage_under_the_profile_prefix(live):
    delivery, service, ids, state, clock, endpoint, smtp, hook, store, *_ = live
    jid = make_job(service, ids['owner'])
    sub = subscription(endpoint_id=endpoint, channels=[{'type': 's3', 'profile_id': 's3-main', 'object_name': 'sales-daily'}])
    delivery_id = switched_on(delivery, ids, jid, sub)
    due(delivery, clock, ids['owner'], delivery_id)
    puts = [r for r in store.requests if r['method'] == 'PUT']
    assert len(puts) == 1
    put = puts[0]
    assert put['path'].startswith('/reports/jobs/sales-daily-') and put['path'].endswith('.csv')
    body = put['body'].decode()
    assert body.splitlines()[0] == 'order_id,amount,region' and 's1' not in body
    assert put['headers'].get('x-amz-server-side-encryption') == 'AES256' and put['headers'].get('Authorization', '').startswith('AWS4-HMAC-SHA256')
    assert delivery.history(ids['owner'], delivery_id)[0]['deliveries'][0]['state'] == 'delivered'


# -- signed webhook -----------------------------------------------------------------------------------------------------------------------------------
def test_an_alert_webhook_is_signed_and_carries_the_message_without_the_hidden_column(live):
    delivery, service, ids, state, clock, endpoint, smtp, hook, store, channel, _ = live
    jid = make_job(service, ids['owner'])
    state['rows'] = [[1, 90, 'EMEA', 'topsecret'], [2, 80, 'APAC', 'topsecret']]
    delivery_id = switched_on(delivery, ids, jid, alert(channels=[{'type': 'webhook', 'url': f'https://{WEBHOOK_HOST}/in'}]))
    due(delivery, clock, ids['owner'], delivery_id)
    assert len(hook.requests) == 1
    request = hook.requests[0]
    headers = {k.lower(): v for k, v in request['headers'].items()}
    expected = hmac.new(SECRET.encode(), headers['x-cdeadmin-timestamp'].encode() + b'.' + request['body'], hashlib.sha256).hexdigest()
    assert headers['x-cdeadmin-signature'].endswith(expected) and headers['x-cdeadmin-key-id'] == 'k1' and request['path'] == '/in'
    payload = json.loads(request['body'])
    assert payload['event'] == 'alert.fired' and payload['value'] == 170 and payload['display'] == 'Orders' and payload['job']['name'] == 'Sales'
    assert 'topsecret' not in request['body'].decode() and 'secret' not in json.dumps(payload['preview'])
    assert headers['x-cdeadmin-delivery'] == delivery.history(ids['owner'], delivery_id)[0]['deliveries'][0]['delivery_id']


def test_a_receiver_that_fails_leaves_an_unknown_outcome_that_is_recorded_and_never_sent_again(live):
    delivery, service, ids, state, clock, endpoint, smtp, hook, store, *_ = live
    hook.status = 503
    jid = make_job(service, ids['owner'])
    state['rows'] = [[1, 500, 'a', 's']]
    delivery_id = switched_on(delivery, ids, jid, alert(fire_on='every_evaluation', channels=[{'type': 'webhook', 'url': f'https://{WEBHOOK_HOST}/in'}]))
    due(delivery, clock, ids['owner'], delivery_id)
    event = delivery.history(ids['owner'], delivery_id)[0]
    assert event['deliveries'][0]['state'] == 'outcome_unknown' and event['deliveries'][0]['code'] == 'http_error' and event['error_class'] == 'delivery_failed'
    assert len(hook.requests) == 1                                        # one attempt; the run is not repeated
    assert delivery.get(ids['owner'], delivery_id)['status'] == 'active'
    hook.status = 200


def test_the_production_webhook_channel_still_refuses_a_loopback_receiver_and_an_unlisted_host(live):
    *_, hook, store, channel, reports = live
    strict = WebhookChannel({'localhost': {'secret': SECRET, 'port': hook.port}})            # the default resolver and transport
    from pgadmin.cdeadmin.bi.webhook import WebhookError
    with pytest.raises(WebhookError) as refused:
        strict.send(f'https://localhost:{hook.port}/in', {'x': 1}, 'd1')
    assert refused.value.code == 'address_refused' and hook.requests == []
    with pytest.raises(WebhookError) as unlisted:
        channel.check_url('https://other.example.test/in')
    assert unlisted.value.code == 'host_not_allowed'
    with pytest.raises(WebhookError) as plain:
        channel.check_url(f'http://{WEBHOOK_HOST}/in')
    assert plain.value.code == 'url_scheme'


def test_an_unsent_message_is_not_what_a_test_run_sends(live):
    """A test evaluation plans every channel and sends nothing, over the real services."""
    delivery, service, ids, state, clock, endpoint, smtp, hook, store, *_ = live
    jid = make_job(service, ids['owner'])
    made = delivery.create(ids['owner'], jid, subscription(endpoint_id=endpoint))
    report = delivery.test(ids['owner'], made['id'])
    assert report['deliveries'][0]['state'] == 'would_send' and smtp.messages == [] and store.requests == [] and hook.requests == []
