"""Native `pg_verifybackup`: check a base backup against its manifest.

Checks, as the vendor tool does: the manifest's own SHA-256, that every listed
file exists with the listed size and checksum, that no unlisted file is present
(the manifest, `pg_wal`, `postgresql.auto.conf`, `recovery.signal` and
`standby.signal` are exempt), and that the WAL ranges named in the manifest are
present and chain with valid record checksums.  Plain directories and tar
backups (uncompressed or gzip, lz4, zstd) are read.  Plain-file hashing runs on
a thread pool.  Nothing is repaired; the result lists every problem found.
"""
import concurrent.futures
import fnmatch
import hashlib
import json
import os
import re
import shutil
import tempfile

from .pg_crc32c import Crc32c
from .pg_tar_stream import BLOCK, Decoder, TarError, _number, _text
from .pg_wal_reader import SEGMENT_NAME, WalError, parse_lsn, read_range

ALGORITHMS = {'CRC32C': Crc32c, 'SHA224': hashlib.sha224, 'SHA256': hashlib.sha256,
              'SHA384': hashlib.sha384, 'SHA512': hashlib.sha512}
IGNORED = ('backup_manifest', 'postgresql.auto.conf', 'recovery.signal', 'standby.signal')
BLOCK_READ = 1024 * 1024


class VerifyError(ValueError):
    """The backup cannot be checked at all (no manifest, unreadable)."""


def load_manifest(directory, manifest_path=None):
    path = manifest_path or os.path.join(directory, 'backup_manifest')
    try:
        with open(path, 'rb') as stream:
            raw = stream.read()
    except OSError:
        raise VerifyError('The backup manifest is missing or unreadable') from None
    marker = raw.rfind(b'\n"Manifest-Checksum": "')
    problems = []
    try:
        data = json.loads(raw.decode('utf8'))
    except (UnicodeError, ValueError):
        raise VerifyError('The backup manifest is not valid JSON') from None
    if marker < 0 or not isinstance(data, dict) or data.get('PostgreSQL-Backup-Manifest-Version') not in (1, 2):
        raise VerifyError('The backup manifest has an unsupported structure')
    recorded = data.get('Manifest-Checksum')
    actual = hashlib.sha256(raw[:marker + 1]).hexdigest()
    if recorded != actual:
        problems.append({'code': 'manifest_checksum', 'file': 'backup_manifest',
                         'message': 'The manifest checksum does not match its contents'})
    files = {}
    for entry in data.get('Files', []):
        name = bytes.fromhex(entry['Encoded-Path']).decode('utf8', 'surrogateescape') if 'Encoded-Path' in entry else entry['Path']
        files[name] = entry
    return data, files, problems


def _digest(path, algorithm, cancelled):
    maker = ALGORITHMS[algorithm]
    state = maker()
    size = 0
    with open(path, 'rb') as stream:
        while block := stream.read(BLOCK_READ):
            if cancelled():
                raise VerifyError('Verification was cancelled')
            state.update(block)
            size += len(block)
    return size, state.hexdigest()


def _ignored(relative, patterns):
    if relative in IGNORED or relative == 'pg_wal' or relative.startswith('pg_wal/'):
        return True
    return any(fnmatch.fnmatch(relative, pattern) for pattern in patterns)


def _disk_files(directory):
    """Relative names of every file, following `pg_tblspc/<oid>` links one level."""
    found = {}
    for current, folders, names in os.walk(directory):
        relative = os.path.relpath(current, directory)
        relative = '' if relative == '.' else relative.replace(os.sep, '/')
        for name in names:
            found[(relative + '/' + name).lstrip('/')] = os.path.join(current, name)
        if relative == 'pg_tblspc':
            for name in list(folders):
                link = os.path.join(current, name)
                if os.path.islink(link):
                    folders.remove(name)
                    for sub, _d, subnames in os.walk(os.path.realpath(link)):
                        part = os.path.relpath(sub, os.path.realpath(link))
                        part = '' if part == '.' else part.replace(os.sep, '/')
                        for item in subnames:
                            found[('pg_tblspc/' + name + '/' + part + '/' + item).replace('//', '/')] = os.path.join(sub, item)
    return found


def verify_backup(directory, *, format='plain', parse_wal=True, skip_checksums=False, ignore=(), manifest_path=None,
                  wal_path=None, jobs=4, exit_on_error=False, on_progress=None, cancel_signal=None):
    """Return a report `{'ok', 'problems', ...}`; raises `VerifyError` only if nothing can be checked."""
    if format not in ('plain', 'tar'):
        raise VerifyError('Backup format must be plain or tar')
    directory = os.path.abspath(str(directory))
    cancelled = lambda: cancel_signal is not None and cancel_signal.is_set()
    data, files, problems = load_manifest(directory, manifest_path)
    report = {'ok': False, 'format': format, 'manifest_version': data['PostgreSQL-Backup-Manifest-Version'],
              'system_identifier': str(data.get('System-Identifier')), 'files_in_manifest': len(files),
              'files_checked': 0, 'bytes_checked': 0, 'problems': problems, 'wal': [], 'checksums_checked': not skip_checksums,
              'native': True}
    scratch = None
    try:
        if format == 'plain':
            _verify_plain(directory, files, report, skip_checksums, tuple(ignore), jobs, on_progress, cancelled, exit_on_error)
            wal_directory = wal_path or os.path.join(directory, 'pg_wal')
        else:
            scratch = tempfile.mkdtemp(prefix='sr-verify-wal-', dir=os.path.dirname(directory) if os.access(os.path.dirname(directory), os.W_OK) else None)
            _verify_tar(directory, files, report, skip_checksums, tuple(ignore), jobs, on_progress, cancelled, scratch, parse_wal)
            wal_directory = wal_path or scratch
        if parse_wal and not (exit_on_error and report['problems']):
            _verify_wal(data, wal_directory, report, cancelled)
        elif not parse_wal:
            report['wal_skipped'] = True
    finally:
        if scratch:
            shutil.rmtree(scratch, ignore_errors=True)
    report['ok'] = not report['problems']
    return report


def _verify_plain(directory, files, report, skip, patterns, jobs, on_progress, cancelled, exit_on_error):
    problems = report['problems']
    disk = _disk_files(directory)
    for name in sorted(set(disk) - set(files)):
        if not _ignored(name, patterns):
            problems.append({'code': 'extra', 'file': name, 'message': 'The file is present on disk but not in the manifest'})

    def check(name):
        entry = files[name]
        if _ignored(name, patterns):
            return None            # exempt names are never compared, as in the vendor tool
        path = disk.get(name)
        if path is None or not os.path.isfile(path):
            return {'code': 'missing', 'file': name, 'message': 'The file is in the manifest but not on disk'}
        algorithm = entry.get('Checksum-Algorithm')
        try:
            if skip or algorithm in (None, 'NONE'):
                size, digest = os.path.getsize(path), None
            else:
                size, digest = _digest(path, algorithm, cancelled)
        except OSError:
            return {'code': 'unreadable', 'file': name, 'message': 'The file could not be read'}
        report_size(size)
        if size != entry['Size']:
            return {'code': 'size', 'file': name, 'message': 'The file has size %d on disk but %d in the manifest' % (size, entry['Size'])}
        if digest is not None and digest != entry['Checksum']:
            return {'code': 'checksum', 'file': name, 'message': 'The checksum of the file does not match the manifest'}
        return None

    done = {'files': 0, 'bytes': 0}

    def report_size(size):
        done['bytes'] += size

    with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, int(jobs))) as pool:
        for outcome in pool.map(check, sorted(files)):
            done['files'] += 1
            if outcome:
                problems.append(outcome)
                if exit_on_error:
                    pool.shutdown(cancel_futures=True)
                    break
            if on_progress and done['files'] % 200 == 0:
                on_progress({'files_checked': done['files'], 'files_total': len(files), 'bytes_checked': done['bytes']})
    report['files_checked'], report['bytes_checked'] = done['files'], done['bytes']


class _TarHasher:
    """Hash tar members as they stream by without writing them anywhere."""

    def __init__(self, prefix, files, skip, problems, seen, spool, record):
        self.prefix, self.files, self.skip, self.problems, self.seen = prefix, files, skip, problems, seen
        self.spool, self.record = spool, record
        self.buffer = bytearray()
        self.current = None
        self.remaining = self.pad = 0
        self.state = None
        self.long_name = None
        self.pax = {}
        self.meta = bytearray()

    def feed(self, data):
        self.buffer += data
        while True:
            if self.remaining:
                if not self.buffer:
                    return
                take = min(self.remaining, len(self.buffer))
                chunk = bytes(self.buffer[:take])
                del self.buffer[:take]
                self.remaining -= take
                self._body(chunk)
                if self.remaining:
                    return
                self._end()
                continue
            if self.pad:
                skip = min(self.pad, len(self.buffer))
                del self.buffer[:skip]
                self.pad -= skip
                if self.pad:
                    return
            if len(self.buffer) < BLOCK:
                return
            block = bytes(self.buffer[:BLOCK])
            del self.buffer[:BLOCK]
            if block == b'\0' * BLOCK:
                continue
            self._header(block)

    def _header(self, block):
        kind = block[156:157] or b'0'
        size = self.pax.get('size') or _number(block[124:136])
        name = _text(block[0:100])
        if block[257:262] == b'ustar' and _text(block[345:500]):
            name = _text(block[345:500]) + '/' + name
        name = self.long_name or self.pax.get('path') or name
        self.remaining = size
        self.pad = (-size) % BLOCK
        self.kind = kind
        if kind in (b'x', b'g', b'L', b'K'):
            self.meta = bytearray()
            self.state = 'meta'
        else:
            self.long_name = None
            self.pax = {}
            self.state = None
            if kind in (b'0', b'7'):
                relative = (self.prefix + name.lstrip('./')) if self.prefix else name[2:] if name.startswith('./') else name
                self.current = relative
                entry = self.files.get(relative)
                self.hasher = None
                self.size = 0
                self.spooled = None
                if entry is not None and not self.skip and entry.get('Checksum-Algorithm') not in (None, 'NONE'):
                    self.hasher = ALGORITHMS[entry['Checksum-Algorithm']]()
                if self.spool is not None and re.fullmatch(r'(pg_wal/)?[0-9A-F]{24}', relative):
                    self.spooled = open(os.path.join(self.spool, relative.split('/')[-1]), 'wb')
                if not size:
                    self._end()
            else:
                self.current = None

    def _body(self, chunk):
        if self.state == 'meta':
            self.meta += chunk
            return
        if self.current is not None:
            self.size += len(chunk)
            if self.hasher is not None:
                self.hasher.update(chunk)
            if self.spooled is not None:
                self.spooled.write(chunk)

    def _end(self):
        if self.state == 'meta':
            text = bytes(self.meta)
            if self.kind == b'L':
                self.long_name = text.split(b'\0')[0].decode('utf8', 'surrogateescape')
            elif self.kind == b'x':
                self.pax = {}
                while text:
                    space = text.index(b' ')
                    length = int(text[:space])
                    key, _, value = text[space + 1:length - 1].decode('utf8', 'surrogateescape').partition('=')
                    self.pax[key] = int(value) if key == 'size' else value
                    text = text[length:]
            self.state = None
            return
        if self.current is None:
            return
        name = self.current
        self.current = None
        if self.spooled is not None:
            self.spooled.close()
        self.seen.add(name)
        self.record['files'] += 1
        self.record['bytes'] += self.size
        entry = self.files.get(name)
        if _ignored(name, ()):
            return
        if entry is None:
            self.problems.append({'code': 'extra', 'file': name, 'message': 'The file is present in an archive but not in the manifest'})
            return
        if self.size != entry['Size']:
            self.problems.append({'code': 'size', 'file': name, 'message': 'The file has size %d in the archive but %d in the manifest' % (self.size, entry['Size'])})
        elif self.hasher is not None and self.hasher.hexdigest() != entry['Checksum']:
            self.problems.append({'code': 'checksum', 'file': name, 'message': 'The checksum of the file does not match the manifest'})


def _verify_tar(directory, files, report, skip, patterns, jobs, on_progress, cancelled, scratch, parse_wal):
    problems = report['problems']
    archives = sorted(name for name in os.listdir(directory) if re.fullmatch(r'(base|pg_wal|[0-9]+)\.tar(\.gz|\.lz4|\.zst)?', name))
    if not any(name.startswith('base.tar') for name in archives):
        problems.append({'code': 'missing', 'file': 'base.tar', 'message': 'The base archive is missing'})
    seen, lock_problems, totals = set(), [], {'files': 0, 'bytes': 0}

    def one(name):
        stem, _, suffix = name.partition('.tar')
        method = {'': 'none', '.gz': 'gzip', '.lz4': 'lz4', '.zst': 'zstd'}[suffix]
        prefix = '' if stem in ('base', 'pg_wal') else 'pg_tblspc/%s/' % stem
        if stem == 'pg_wal':
            prefix = 'pg_wal/'
        local_problems, local_seen, record = [], set(), {'files': 0, 'bytes': 0}
        hasher = _TarHasher(prefix, files, skip, local_problems, local_seen, scratch if parse_wal else None, record)
        decoder = Decoder(method)
        try:
            with open(os.path.join(directory, name), 'rb') as stream:
                while block := stream.read(BLOCK_READ):
                    if cancelled():
                        raise VerifyError('Verification was cancelled')
                    hasher.feed(decoder.feed(block))
            decoder.finish()
        except (TarError, OSError, ValueError, EOFError) as error:
            local_problems.append({'code': 'archive', 'file': name, 'message': 'The archive cannot be read (%s)' % error})
        return local_problems, local_seen, record

    with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, int(jobs))) as pool:
        for local_problems, local_seen, record in pool.map(one, archives):
            problems.extend(local_problems)
            seen |= local_seen
            totals['files'] += record['files']
            totals['bytes'] += record['bytes']
    for name in sorted(files):
        if name not in seen and not _ignored(name, patterns):
            problems.append({'code': 'missing', 'file': name, 'message': 'The file is in the manifest but in no archive'})
    report['files_checked'], report['bytes_checked'] = totals['files'], totals['bytes']
    report['archives'] = archives


def _verify_wal(data, directory, report, cancelled):
    ranges = data.get('WAL-Ranges') or []
    if not ranges:
        report['problems'].append({'code': 'wal', 'file': 'backup_manifest', 'message': 'The manifest has no WAL ranges'})
        return
    for item in ranges:
        if cancelled():
            raise VerifyError('Verification was cancelled')
        try:
            summary = read_range(directory, int(item['Timeline']), parse_lsn(item['Start-LSN']), parse_lsn(item['End-LSN']))
            report['wal'].append(summary)
        except (WalError, OSError, KeyError, ValueError) as error:
            report['problems'].append({'code': 'wal', 'file': 'pg_wal', 'message': 'WAL range %s to %s on timeline %s: %s' % (
                item.get('Start-LSN'), item.get('End-LSN'), item.get('Timeline'), error)})
