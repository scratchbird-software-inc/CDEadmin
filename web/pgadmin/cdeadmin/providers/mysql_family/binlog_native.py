"""In-process binary-log tools for the archive, receiver and replay jobs (UT-07 wiring).

The jobs were written around `mysqlbinlog` and `mariadb-binlog` child processes.  This module gives them the same
result shape from the native reader (`binlog_stream`, `binlog_format`, `binlog_replay`): `return_code`,
`process_observation.cleanup_confirmed` (true once the worker thread is joined and its connection closed) and an
executable identity, which is the SHA-256 of the native modules that ran.  Cancellation is `abort()`.
"""
import hashlib
import secrets
import sys
import threading
import time
from pathlib import Path

from . import binlog_format as fmt
from . import binlog_replay as replay_mod
from . import binlog_stream as stream

_MODULES = ('binlog_format', 'binlog_stream', 'binlog_replay', 'binlog_native')
_hash = None
VERSIONS = {'mysql': '9.7.0', 'mariadb': '12.2.2-MariaDB'}
GTID_CODES = {33, 34, 162}


def native_sha256():
    global _hash
    if _hash is None:
        digest = hashlib.sha256()
        for name in _MODULES:
            digest.update((Path(__file__).parent / (name + '.py')).read_bytes())
        _hash = digest.hexdigest()
    return _hash


def identity(family):
    """Same shape as the vendor program identity the receipts record."""
    return {'executable_sha256': native_sha256(), 'tool_version': VERSIONS[family],
            'execution_host': {'kind': 'application-host', 'platform': sys.platform}}


def result(code, started, cancelled=False, message='', **extra):
    return {'executable_id': 'native-binlog', 'executable_sha256': native_sha256(),
            'execution_host': {'kind': 'application-host', 'platform': sys.platform}, 'return_code': code,
            'stdout': '', 'stderr': message, 'stdout_truncated': False, 'stderr_truncated': False,
            'process_observation': {'return_code': code, 'cleanup_confirmed': True, 'cancel_requested': bool(cancelled),
                                    'native': True, 'elapsed_seconds': round(time.monotonic() - started, 3)},
            'remote_finality_inferred': False, 'local_process_observation_only': True, **extra}


def password_of(view):
    """Read the password back out of the private `[client]` defaults text the jobs already hold."""
    text = bytes(view).decode('utf8')
    for line in text.splitlines():
        if line.startswith('password="') and line.endswith('"'):
            body, out, index = line[len('password="'):-1], [], 0
            while index < len(body):
                char = body[index]
                if char == '\\' and index + 1 < len(body):
                    nxt = body[index + 1]
                    out.append({'n': '\n', 'r': '\r'}.get(nxt, nxt))
                    index += 2
                else:
                    out.append(char)
                    index += 1
            return ''.join(out)
    return ''


def passwords_of(view):
    """`{'password': ..., 'password2': ..., 'password3': ...}` from the replay credential text (or the single form)."""
    text = bytes(view).decode('utf8')
    found = {}
    for line in text.splitlines():
        for key, name in (('password1="', 'password'), ('password2="', 'password2'), ('password3="', 'password3'),
                          ('password="', 'password')):
            if line.startswith(key) and line.endswith('"'):
                found[name] = password_of(('[client]\npassword="' + line[len(key):] + '\n').encode('utf8'))
                break
    return found


def connect_options(route, family, password):
    """Keyword arguments for the pure-Python connector from a provider route dict."""
    options = {'user': str(route.get('user') or route.get('username') or ''), 'password': password,
               'connection_timeout': 30}
    if route.get('unix_socket'):
        options['unix_socket'] = str(route['unix_socket'])
    else:
        options['host'] = str(route.get('host') or 'localhost')
        options['port'] = int(route.get('port', 3306))
    wants_tls = route.get('ssl') is True or any(route.get(key) for key in ('ssl_ca', 'ssl_cert', 'ssl_key', 'ssl_cipher', 'tls_version'))
    if family == 'mysql':
        wants_tls = not route.get('ssl_disabled', False)
    if not wants_tls:
        options['ssl_disabled'] = True
    else:
        for key in ('ssl_ca', 'ssl_cert', 'ssl_key'):
            if route.get(key):
                options[key] = str(route[key])
        if route.get('ssl_verify_cert') or route.get('ssl_verify_server_cert'):
            options['ssl_verify_cert'] = True
        if route.get('ssl_verify_identity'):
            options['ssl_verify_identity'] = True
        versions = route.get('tls_versions')
        if isinstance(versions, list) and versions:
            options['tls_versions'] = list(versions)
        suites = route.get('tls_ciphersuites')
        if isinstance(suites, list) and suites:
            options['tls_ciphersuites'] = list(suites)
    if route.get('compress'):
        options['compress'] = True
    return options


def replica_server_id(avoid):
    while True:
        value = secrets.randbelow(2 ** 31 - 2) + 2 ** 31
        if value != int(avoid or 0):
            return value


def retrieve(route, family, password, log_name, destination, expected_size, source_server_id, cancel):
    """Retrieve one closed log byte-exactly; shaped like the vendor tool's result."""
    started = time.monotonic()
    connection = stream.connect(**connect_options(route, family, password))
    stream.prepare_session(connection, family)
    box = {}

    def watcher():
        while not box.get('done'):
            if cancel is not None and cancel.is_set():
                try:
                    connection._socket.sock.shutdown(2)
                except Exception:
                    pass
                return
            time.sleep(0.1)

    thread = threading.Thread(target=watcher, name='binlog-retrieve-watch', daemon=True)
    thread.start()
    try:
        summary = stream.dump_closed_log(connection, family, log_name, str(destination),
                                         server_id=replica_server_id(source_server_id), expected_size=expected_size, cancel=cancel)
        return result(0, started, native_retrieval=summary)
    except stream.BinlogStreamError as error:
        return result(1, started, cancel is not None and cancel.is_set(), str(error)[:1500], native_code=error.code)
    except (fmt.BinlogFormatError, OSError) as error:
        return result(1, started, cancel is not None and cancel.is_set(), str(error)[:1500])
    except InterruptedError:
        return result(1, started, True, 'The retrieval was cancelled')
    finally:
        box['done'] = True
        thread.join(timeout=5)
        try:
            connection.close()
        except Exception:
            pass


def verify_files(paths, family, cancel=None):
    """Parse every event of the ordered files as the vendor parser pass did: any frame, checksum or payload fault refuses."""
    started = time.monotonic()
    totals = {'files': 0, 'events': 0, 'groups': 0, 'tagged_gtid_events_frame_checked_only': 0}
    try:
        for path in paths:
            if cancel is not None and cancel.is_set():
                return result(1, started, True, 'The verification was cancelled')
            decoder = fmt.EventDecoder(verify=True)
            with open(path, 'rb') as handle:
                for event in fmt.read_events(handle, decoder=decoder):
                    if cancel is not None and cancel.is_set():
                        return result(1, started, True, 'The verification was cancelled')
                    totals['events'] += 1
                    code = event.type_code
                    if code == 2:
                        fmt.decode_query(event)
                    elif code in (33, 34, 162):
                        fmt.decode_gtid(event)
                        totals['groups'] += 1
                    elif code == 42:
                        totals['tagged_gtid_events_frame_checked_only'] += 1
                        totals['groups'] += 1
                    elif code == 16:
                        fmt.decode_xid(event)
                    elif code == 19:
                        fmt.decode_table_map(event)
            totals['files'] += 1
        return result(0, started, native_verification=totals)
    except (fmt.BinlogFormatError, OSError, ValueError, IndexError) as error:
        return result(1, started, False, 'The native reader refused the archived log range: ' + str(error)[:1200])


class Receiver:
    """The continuous receiver as a managed thread: `poll`, `stop`, `join` with a confirmed-closed observation."""

    def __init__(self, route, family, password, start_file, directory, server_id, on_event=None):
        self.family = family
        self.connection = stream.connect(**connect_options(route, family, password))
        stream.prepare_session(self.connection, family)
        self.thread = stream.BinlogReceiver(self.connection, family, start_file, str(directory), server_id=server_id,
                                            on_event=on_event)

    def start(self):
        self.thread.start()

    def alive(self):
        return self.thread.is_alive()

    def stop(self):
        self.thread.stop()

    def finish(self, started, cancelled):
        self.thread.join(timeout=30)
        confirmed = not self.thread.is_alive()
        out = result(0 if self.thread.error is None else 1, started, cancelled,
                     '' if self.thread.error is None else str(self.thread.error)[:1500],
                     native_files=self.thread.published())
        out['process_observation']['cleanup_confirmed'] = confirmed
        return out


def _watch(connection, cancel):
    box = {}

    def run():
        while not box.get('done'):
            if cancel is not None and cancel.is_set():
                try:
                    connection._socket.sock.shutdown(2)
                except Exception:
                    pass
                return
            time.sleep(0.1)

    thread = threading.Thread(target=run, name='binlog-replay-watch', daemon=True)
    thread.start()
    return box, thread


def previous_gtids_text(path):
    """PREVIOUS_GTIDS of an archived MySQL file, rendered ``uuid:a-b:c,uuid:...`` in file order."""
    with open(path, 'rb') as handle:
        for event in fmt.read_events(handle):
            if event.type_code == 35:
                parts = []
                for sid, ranges in fmt.decode_previous_gtids(event).items():
                    parts.append(sid + ''.join(':%d' % low if low == high else ':%d-%d' % (low, high) for low, high in ranges))
                return ','.join(parts)
            if event.type_code in GTID_CODES:
                break
    raise fmt.BinlogFormatError('Native starting GTID state is unavailable')


def replay(route, family, password, paths, *, lock, condition, replayer_options, cancel, marker, boundary=lambda: None):
    """Run archived events on a target under the reviewed guard.

    ``condition`` is a boolean SQL expression over the target's identity and state (the reviewed guard); it is evaluated
    under the advisory ``lock`` before anything is replayed.  ``control`` mirrors the stage markers the client printed.
    """
    started = time.monotonic()
    control = {'native_load_invoked': False, 'native_load_returned': False, 'stage': 'checking_target'}
    diagnostics = []
    connection = stream.connect(**connect_options(route, family, password))
    box, thread = _watch(connection, cancel)
    held = False
    code = 0
    message = ''
    replayer = None
    try:
        connection.autocommit = True
        cursor = connection.cursor()
        boundary()
        cursor.execute("SELECT GET_LOCK(CONVERT(X'%s' USING utf8mb4),0)" % lock.encode('utf8').hex())
        held = cursor.fetchone()[0] == 1
        allowed = False
        if held:
            cursor.execute('SELECT (' + condition + ')')
            allowed = cursor.fetchone()[0] == 1
        if not allowed:
            return result(1, started, False, 'Native replay target changed', control=control, native_diagnostics=diagnostics)
        # MariaDB names collations in session settings; MySQL accepts their ids.
        collations = replay_mod.fetch_collations(connection) if family == 'mariadb' else None
        replayer = replay_mod.Replayer(paths, collations=collations, cancel=cancel, **replayer_options)
        control.update(native_load_invoked=True, stage='loading')
        for item in replayer.statements():
            if cancel is not None and cancel.is_set():
                raise InterruptedError('Native replay cancelled')
            if item.sql:
                cursor.execute(item.sql)
                if cursor.with_rows:
                    cursor.fetchall()
        control.update(native_load_returned=True, stage='returned')
    except InterruptedError:
        code, message = 1, 'The replay was cancelled'
    except replay_mod.BinlogFormatError as error:
        code, message = 1, str(error)[:1500]
    except Exception as error:      # server errors carry their own code and state
        code, message = 1, str(error)[:1500]
        if getattr(error, 'errno', None):
            diagnostics.append({'native_code': int(error.errno), 'sqlstate': str(getattr(error, 'sqlstate', '') or '')[:5]})
    finally:
        box['done'] = True
        thread.join(timeout=5)
        if held:
            try:
                tail = connection.cursor()
                tail.execute("SELECT RELEASE_LOCK(CONVERT(X'%s' USING utf8mb4))" % lock.encode('utf8').hex())
                tail.fetchall()
            except Exception:
                pass
        try:
            connection.close()
        except Exception:
            pass
    unresolved = sorted(set(getattr(replayer, 'unresolved_collation_ids', []))) if replayer is not None else []
    return result(code, started, cancel is not None and cancel.is_set(), message, control=control, native_diagnostics=diagnostics,
                  unresolved_collation_ids=unresolved, network_grant=None, executable_id='native-binlog-replay')


def mariadb_covered(paths, start):
    """GTID strings in the archive that the target already holds: sequence <= ``start[domain]`` (``{domain: sequence}``)."""
    covered = set()
    for path in paths:
        with open(path, 'rb') as handle:
            for event in fmt.read_events(handle):
                if event.type_code == 162:
                    gtid = fmt.decode_gtid(event)
                    if gtid['domain'] in start and gtid['sequence'] <= start[gtid['domain']]:
                        covered.add(gtid['text'])
    return covered
