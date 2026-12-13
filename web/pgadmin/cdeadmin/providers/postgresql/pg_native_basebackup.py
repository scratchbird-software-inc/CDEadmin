"""Native `pg_basebackup`: a physical base backup over the replication protocol.

Runs in process on the application host.  A walsender streams the cluster as
tar archives which are extracted (plain format) or stored (tar format), the
server writes the backup manifest, and with `wal_method='stream'` a second
connection on its own thread receives the WAL the backup needs.  Server-side
compression (gzip, lz4, zstd) is passed through; client-side compression is
applied while storing tar archives.  Incremental backups upload the previous
manifest first.  No vendor program is started.
"""
import ctypes
import hashlib
import os
import secrets
import shutil
import sys
import time

from psycopg import pq
from psycopg.conninfo import make_conninfo

from .continuity import ContinuityError, backup_options
from .pg_replication import (ReplicationConnection, ReplicationError, WalStreamer, _text, _error, identifier, literal)
from .pg_tar_stream import Decoder, Encoder, TarError, TarExtractor
from .pg_wal_reader import lsn_text, parse_lsn

METHODS = {'gzip': '.gz', 'lz4': '.lz4', 'zstd': '.zst', 'none': ''}


class BackupError(RuntimeError):
    """The native base backup failed; `partial` says whether files remain."""


def parse_compression(text, format):
    """`[client-|server-]method[:detail]` or a bare level; returns (where, method, detail)."""
    text = (text or '').strip()
    if not text or text in ('none', '0'):
        return None, 'none', None
    where = None
    for prefix in ('client-', 'server-'):
        if text.startswith(prefix):
            where, text = prefix[:-1], text[len(prefix):]
    method, _, detail = text.partition(':')
    if method.isdigit():
        method, detail = 'gzip', method
    if method not in METHODS or method == 'none':
        raise BackupError('Compression method %s is not available (use gzip, lz4 or zstd)' % method)
    if where is None:
        where = 'server' if format == 'plain' else 'client'
    if where == 'client' and format == 'plain':
        raise BackupError('Client-side compression applies only to the tar format; use server- with plain')
    return where, method, detail or None


def _level(detail):
    if detail is None:
        return None
    if detail.isdigit():
        return int(detail)
    for item in detail.split(','):
        key, _, value = item.partition('=')
        if key.strip() == 'level' and value.strip().lstrip('-').isdigit():
            return int(value)
    raise BackupError('Compression detail %r is not understood' % detail)


def _server_detail(detail):
    if detail is None:
        return None
    return 'level=' + detail if detail.isdigit() else detail


def base_backup_command(options, *, incremental):
    parts = ['LABEL ' + literal(options['label']),
             'PROGRESS ' + ('true' if options['estimate_size'] else 'false'),
             'CHECKPOINT ' + literal(options['checkpoint']),
             'WAL ' + ('true' if options['wal_method'] == 'fetch' else 'false'),
             'TABLESPACE_MAP ' + ('true' if options['format'] == 'tar' else 'false'),
             'VERIFY_CHECKSUMS ' + ('true' if options['verify_page_checksums'] else 'false'),
             'MANIFEST ' + literal('yes'),
             'MANIFEST_CHECKSUMS ' + literal(options['manifest_checksums'])]
    where, method, detail = options['_compression']
    if where == 'server':
        parts.append('COMPRESSION ' + literal(method))
        if _server_detail(detail):
            parts.append('COMPRESSION_DETAIL ' + literal(_server_detail(detail)))
    if options['max_rate_kib'] is not None:
        parts.append('MAX_RATE %d' % options['max_rate_kib'])
    if incremental:
        parts.append('INCREMENTAL')
    return 'BASE_BACKUP (' + ', '.join(parts) + ')'


def sync_tree(root, method='fsync'):
    if method == 'syncfs':
        if not sys.platform.startswith('linux'):
            raise BackupError('syncfs is available on Linux only')
        descriptor = os.open(root, os.O_RDONLY)
        try:
            if ctypes.CDLL(None, use_errno=True).syncfs(descriptor) != 0:
                raise OSError(ctypes.get_errno(), 'syncfs failed')
        finally:
            os.close(descriptor)
        return
    for directory, _folders, files in os.walk(root):
        for name in files:
            path = os.path.join(directory, name)
            if os.path.islink(path):
                continue
            fd = os.open(path, os.O_RDONLY)
            try:
                os.fsync(fd)
            finally:
                os.close(fd)
        fd = os.open(directory, os.O_RDONLY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)


def recovery_settings(parameters, slot):
    """`primary_conninfo` without the password, and the slot name when one is used."""
    keep = {key: str(value) for key, value in parameters.items()
            if key not in {'service', 'passfile', 'replication', 'dbname', 'password', 'sslpassword', 'fallback_application_name'}
            and value not in (None, '')}
    keep['application_name'] = str(parameters.get('application_name') or 'walreceiver')
    conninfo = make_conninfo('', **keep)
    text = "primary_conninfo = '" + conninfo.replace('\\', '\\\\').replace("'", "''") + "'\n"
    if slot:
        text += "primary_slot_name = '" + slot.replace("'", "''") + "'\n"
    return text


def base_backup(parameters, destination, options=None, *, tablespaces=(), incremental_manifest=None,
                on_progress=None, cancel_signal=None, keep_on_error=False):
    """Take a physical backup into `destination` and return a receipt."""
    try:
        options = backup_options(options or {})
    except ContinuityError as error:
        raise BackupError(str(error)) from None
    options['_compression'] = parse_compression(options['compression'], options['format'])
    if options['format'] == 'tar' and options['write_recovery_conf']:
        raise BackupError('Standby configuration is written into plain backups only')
    if options['wal_method'] == 'stream' and options['format'] == 'tar' and options['_compression'][0] == 'server':
        raise BackupError('Streamed WAL in a tar backup is compressed on the client; use client- compression')
    destination = os.path.abspath(str(destination))
    mapping = {str(old): str(new) for old, new in tablespaces}
    cancelled = (lambda: cancel_signal is not None and cancel_signal.is_set())
    started = time.monotonic()
    created = []
    owned = []          # destination directories this call may remove again (never a refused one)
    streamer = connection = None
    receipt = {'format': options['format'], 'wal_method': options['wal_method'], 'archives': [], 'tablespaces': [],
               'native': True}
    try:
        if os.path.exists(destination):
            if os.listdir(destination):
                raise BackupError('The backup directory must be empty')
        else:
            os.makedirs(destination, mode=0o700)
            created.append(destination)
        owned.append(destination)
        connection = ReplicationConnection(parameters)
        if not 180000 <= connection.server_version < 190000:
            raise BackupError('Physical backup requires a PostgreSQL 18 server')
        identity = connection.identify()
        segment_size = _segment_size(connection.show('wal_segment_size'))
        receipt.update(system_identifier=identity['system_identifier'], server_version=connection.server_version,
                       segment_size=segment_size)
        slot, temporary = _slot_policy(connection, options, receipt)
        if incremental_manifest is not None:
            with open(incremental_manifest, 'rb') as stream:
                connection.upload('UPLOAD_MANIFEST', stream.read())
            receipt['incremental'] = True
        connection.send(base_backup_command(options, incremental=incremental_manifest is not None))
        start_lsn, timeline = _tuple_result(connection, 'start')
        spaces = _tablespace_result(connection)
        receipt.update(start_lsn=start_lsn, timeline=int(timeline))
        total = sum(int(item['size'] or 0) for item in spaces) * 1024 if options['estimate_size'] else 0
        receipt['tablespaces'] = spaces
        for item in spaces:
            if item['location'] and options['format'] == 'plain' and item['location'] not in mapping:
                connection.request_cancel()
                raise BackupError('Map tablespace %s (%s) to a directory on this host' % (item['oid'], item['location']))
        if options['wal_method'] == 'stream':
            streamer = WalStreamer(parameters, os.path.join(destination, 'pg_wal') if options['format'] == 'plain' else
                                   os.path.join(destination, '_wal_stream'), start=parse_lsn(start_lsn), timeline=int(timeline),
                                   segment_size=segment_size, slot=slot, sync=options['sync'], temporary_slot=temporary)
            streamer.start()
        _copy_archives(connection, destination, options, mapping, receipt, total, on_progress, cancelled)
        end_lsn, end_timeline = _tuple_result(connection, 'end')
        _drain(connection)
        receipt.update(end_lsn=end_lsn, end_timeline=int(end_timeline))
        if streamer is not None:
            streamer.stop_at(parse_lsn(end_lsn))
            streamer.join(timeout=300)
            if streamer.is_alive():
                streamer.abort()
                raise BackupError('WAL streaming did not finish')
            if streamer.error is not None:
                raise BackupError('WAL streaming failed: ' + str(streamer.error))
            receipt['wal_stream'] = {'segments': streamer.segments, 'received_through': lsn_text(streamer.written)}
            if options['format'] == 'tar':
                _wal_tar(destination, options, receipt)
        if options['write_recovery_conf']:
            _write_recovery(destination, parameters, slot if not temporary else None, receipt)
        _manifest_receipt(destination, receipt)
        if options['sync']:
            sync_tree(destination, options['sync_method'])
            for target in set(mapping.values()):
                if os.path.isdir(target):
                    sync_tree(target, options['sync_method'])
            receipt['synchronized'] = options['sync_method']
        receipt['elapsed_seconds'] = round(time.monotonic() - started, 3)
        return receipt
    except (ReplicationError, TarError, OSError) as error:
        if streamer is not None:
            streamer.abort()
        _clean(created, destination, mapping, receipt, keep_on_error, owned)
        raise BackupError(str(error)) from error
    except BaseException:
        if streamer is not None:
            streamer.abort()
        _clean(created, destination, mapping, receipt, keep_on_error, owned)
        raise
    finally:
        if connection is not None:
            connection.close()
        if streamer is not None and streamer.is_alive():
            streamer.abort()
            streamer.join(timeout=10)


def _segment_size(text):
    units = {'B': 1, 'kB': 1024, 'MB': 1024 ** 2, 'GB': 1024 ** 3}
    for unit in ('kB', 'MB', 'GB', 'B'):
        if text.endswith(unit):
            return int(text[:-len(unit)]) * units[unit]
    raise BackupError('WAL segment size %r is not understood' % text)


def _slot_policy(connection, options, receipt):
    """Create (or reuse) the replication slot the streaming connection will use."""
    if options['wal_method'] != 'stream' or options['no_slot']:
        return None, False
    if options['slot']:
        if options['create_slot']:
            connection.simple('CREATE_REPLICATION_SLOT %s PHYSICAL (RESERVE_WAL)' % identifier(options['slot']))
            receipt['slot_created'] = options['slot']
        return options['slot'], False
    name = 'scratchrobin_basebackup_' + secrets.token_hex(6)     # created on the WAL connection (temporary slots are session-bound)
    receipt['temporary_slot'] = name
    return name, True


def _tuple_result(connection, label):
    result = connection.pgconn.get_result()
    if result is None or result.status != pq.ExecStatus.TUPLES_OK or result.ntuples != 1:
        raise _error(result, 'The server did not report the %s of the backup' % label)
    return _text(result.get_value(0, 0)), _text(result.get_value(0, 1))


def _tablespace_result(connection):
    result = connection.pgconn.get_result()
    if result is None or result.status != pq.ExecStatus.TUPLES_OK:
        raise _error(result, 'The server did not list the tablespaces')
    spaces = []
    for row in range(result.ntuples):
        size = _text(result.get_value(row, 2))
        spaces.append({'oid': _text(result.get_value(row, 0)), 'location': _text(result.get_value(row, 1)),
                       'size': int(size) if size is not None else None})
    return spaces


def _drain(connection):
    failure = None
    for result in connection.results():
        if result.status in (pq.ExecStatus.FATAL_ERROR, pq.ExecStatus.BAD_RESPONSE):
            failure = _error(result, 'The server reported a backup error')
    if failure:
        raise failure


def _copy_archives(connection, destination, options, mapping, receipt, total, on_progress, cancelled):
    result = connection.pgconn.get_result()
    if result is None or result.status != pq.ExecStatus.COPY_OUT:
        raise _error(result, 'The server did not start the backup stream')
    where, method, detail = options['_compression']
    sink = None
    manifest = None
    received = 0
    current = None
    for message in connection.copy_chunks(cancelled):
        kind, body = message[:1], message[1:]
        if kind == b'n':
            if sink:
                sink.close()
            name, location = (body.split(b'\0') + [b'', b''])[:2]
            current = {'name': name.decode('utf8'), 'location': location.decode('utf8') or None, 'bytes': 0}
            sink = _open_sink(destination, current, options, mapping, receipt)
        elif kind == b'm':
            if sink:
                sink.close()
                sink = None
            manifest = open(os.path.join(destination, 'backup_manifest'), 'wb')
            current = {'name': 'backup_manifest', 'location': None, 'bytes': 0}
        elif kind == b'd':
            received += len(body)
            current['bytes'] += len(body)
            (manifest if manifest is not None else sink).write(body)
        elif kind == b'p':
            if on_progress:
                on_progress({'bytes_received': received, 'bytes_total': total or None, 'archive': current and current['name']})
        else:
            raise BackupError('Unexpected backup message %r' % kind)
    if sink:
        sink.close()
    if manifest:
        manifest.flush()
        manifest.close()
        receipt['archives'].append(current)
    receipt['bytes_received'] = received


class _PlainSink:
    def __init__(self, root, links, decoder):
        self.extractor = TarExtractor(root, links=links)
        self.decoder = decoder
        self.root = root

    def write(self, data):
        self.extractor.feed(self.decoder.feed(data))

    def close(self):
        self.decoder.finish()
        self.extractor.close()


class _TarSink:
    def __init__(self, path, encoder):
        self.stream = open(path, 'wb')
        self.encoder = encoder

    def write(self, data):
        self.stream.write(self.encoder.feed(data) if self.encoder else data)

    def close(self):
        if self.encoder:
            self.stream.write(self.encoder.finish())
        self.stream.flush()
        self.stream.close()


def _open_sink(destination, current, options, mapping, receipt):
    where, method, detail = options['_compression']
    receipt['archives'].append(current)
    name = current['name']
    if options['format'] == 'plain':
        decoder = Decoder(method if where == 'server' else 'none')
        if current['location']:
            root = mapping[current['location']]
            current['extracted_to'] = root
            os.makedirs(root, mode=0o700, exist_ok=True)
            return _PlainSink(root, {}, decoder)
        links = {'pg_tblspc/' + item['oid']: mapping[item['location']] for item in receipt['tablespaces'] if item['location']}
        current['extracted_to'] = destination
        return _PlainSink(destination, links, decoder)
    encoder = None
    if where == 'client':
        encoder = Encoder(method, _level(detail))
        name += METHODS[method]
    current['stored_as'] = name
    return _TarSink(os.path.join(destination, name), encoder)


def _wal_tar(destination, options, receipt):
    """Tar format with streamed WAL: pack the received segments as `pg_wal.tar`."""
    import tarfile
    directory = os.path.join(destination, '_wal_stream')
    where, method, detail = options['_compression']
    name = 'pg_wal.tar' + (METHODS[method] if where == 'client' else '')
    path = os.path.join(destination, name)
    encoder = Encoder(method if where == 'client' else 'none', _level(detail))
    with open(path, 'wb') as out:
        class Writer:
            def write(self, data):
                out.write(encoder.feed(bytes(data)))
            def flush(self):
                pass
        with tarfile.open(fileobj=Writer(), mode='w|', format=tarfile.USTAR_FORMAT) as archive:
            for segment in sorted(os.listdir(directory)):
                archive.add(os.path.join(directory, segment), arcname=segment)
        out.write(encoder.finish())
    shutil.rmtree(directory)
    receipt['archives'].append({'name': name, 'location': None, 'stored_as': name, 'bytes': os.path.getsize(path)})


def _write_recovery(destination, parameters, slot, receipt):
    signal = os.path.join(destination, 'standby.signal')
    open(signal, 'wb').close()
    with open(os.path.join(destination, 'postgresql.auto.conf'), 'a', encoding='utf8') as stream:
        stream.write(recovery_settings(parameters, slot))
    receipt['recovery_conf'] = {'standby_signal': True, 'primary_conninfo_password': 'omitted'}


def _manifest_receipt(destination, receipt):
    path = os.path.join(destination, 'backup_manifest')
    if os.path.isfile(path):
        with open(path, 'rb') as stream:
            receipt['manifest_sha256'] = hashlib.sha256(stream.read()).hexdigest()


def _clean(created, destination, mapping, receipt, keep, owned):
    receipt['cleaned'] = not keep and destination in owned
    if keep or destination not in owned:
        return
    for archive in receipt['archives']:
        root = archive.get('extracted_to')
        if root and root != destination and os.path.isdir(root):
            shutil.rmtree(root, ignore_errors=True)
    if destination in created:
        shutil.rmtree(destination, ignore_errors=True)
    elif os.path.isdir(destination):
        for entry in os.listdir(destination):
            path = os.path.join(destination, entry)
            shutil.rmtree(path, ignore_errors=True) if os.path.isdir(path) and not os.path.islink(path) else os.unlink(path)
