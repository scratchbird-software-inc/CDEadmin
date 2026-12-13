"""PostgreSQL custom-format archive (``pg_dump -Fc``) reader and writer (UT-04).

The layout follows the PostgreSQL 18 source (``pg_backup_archiver.c``,
``pg_backup_custom.c``, ``compress_io.c``), which the PostgreSQL licence lets
this product consult and reuse.  Archives written here are read by the vendor
``pg_restore``, and archives written by ``pg_dump`` are read here; both
directions are verified in ``tools/tests/test_postgresql_native_dump.py``.

No database access and no external process: only bytes.

Layout (archive version 1.16, integers 4 bytes, offsets 8 bytes):

    "PGDMP" major minor rev intSize offSize format(1) compression
    createDate (7 ints)  dbname  remoteVersion  dumpVersion
    TOC: count, then per entry the fields of :class:`TocEntry` (see ``_write_toc``)
    data blocks: byte 1, int dumpId, then chunks (int length + bytes) of one
    compressed stream, closed by an int 0.

Integers are a sign byte followed by ``intSize`` magnitude bytes, little
endian; strings are an int length (-1 for NULL) and the bytes.
"""
import dataclasses
from dataclasses import dataclass, field
import io
import os
import struct
import time
import zlib

MAGIC = b'PGDMP'
VERSION = (1, 16, 0)
INT_SIZE = 4
OFF_SIZE = 8
FORMAT_CUSTOM = 1
BLK_DATA = 1
BLK_BLOBS = 3

COMPRESSION_NONE = 0
COMPRESSION_GZIP = 1
COMPRESSION_LZ4 = 2
COMPRESSION_ZSTD = 3

OFFSET_NOT_SET = 1
OFFSET_SET = 2
OFFSET_NO_DATA = 3

SECTION_NONE = 1
SECTION_PRE_DATA = 2
SECTION_DATA = 3
SECTION_POST_DATA = 4

CHUNK = 64 * 1024


class ArchiveError(ValueError):
    """The archive is malformed or uses a feature this reader does not support."""


@dataclass
class TocEntry:
    dump_id: int
    tag: str
    desc: str
    section: int
    defn: str = ''
    drop_stmt: str = ''
    copy_stmt: str = ''
    namespace: str = ''
    tablespace: str = ''
    tableam: str = ''
    relkind: int = 0
    owner: str = ''
    dependencies: list = field(default_factory=list)
    catalog_tableoid: int = 0
    catalog_oid: int = 0
    had_dumper: bool = False       # the entry has a data block
    data_pos: int = 0
    data_state: int = OFFSET_NO_DATA


# ------------------------------------------------------------------ primitives

def _int(value):
    sign = 1 if value < 0 else 0
    return bytes([sign]) + abs(value).to_bytes(INT_SIZE, 'little')


def _string(value):
    if value is None:
        return _int(-1)
    raw = value.encode('utf8')
    return _int(len(raw)) + raw


def _offset(position, state):
    return bytes([state]) + position.to_bytes(OFF_SIZE, 'little')


class _Reader:
    def __init__(self, stream):
        self.stream = stream
        self.int_size = INT_SIZE
        self.off_size = OFF_SIZE
        self.version = 0

    def bytes(self, count):
        data = self.stream.read(count)
        if len(data) != count:
            raise ArchiveError('Archive ends inside a field')
        return data

    def int(self):
        sign = self.bytes(1)[0] if self.version > (1 << 16) else 0
        magnitude = int.from_bytes(self.bytes(self.int_size), 'little')
        return -magnitude if sign else magnitude

    def string(self):
        length = self.int()
        if length < 0:
            return None
        return self.bytes(length).decode('utf8')

    def offset(self):
        flag = self.bytes(1)[0]
        if flag not in (OFFSET_NOT_SET, OFFSET_NO_DATA, OFFSET_SET):
            raise ArchiveError('Unexpected data offset flag %d' % flag)
        value = int.from_bytes(self.bytes(self.off_size), 'little')
        return flag, value


# ---------------------------------------------------------------------- reader

class ArchiveReader:
    """Read a custom-format archive from a seekable binary file."""

    def __init__(self, stream):
        self.stream = stream
        self._r = _Reader(stream)
        self.toc = []
        self._read_header()
        self._read_toc()

    @classmethod
    def open(cls, path):
        return cls(open(path, 'rb'))

    def close(self):
        self.stream.close()

    def _read_header(self):
        r = self._r
        if r.bytes(5) != MAGIC:
            raise ArchiveError('The file is not a PostgreSQL custom-format archive')
        major, minor, rev = r.bytes(3)
        r.version = (major * 256 + minor) * 256 + rev
        if (major, minor) < (1, 14) or (major, minor) > (VERSION[0], VERSION[1]):
            raise ArchiveError('Archive version %d.%d.%d is not supported (1.14 to 1.16)' % (major, minor, rev))
        r.int_size = r.bytes(1)[0]
        r.off_size = r.bytes(1)[0]
        if r.int_size > 32 or r.off_size > 32:
            raise ArchiveError('Archive integer or offset size is not plausible')
        if r.bytes(1)[0] != FORMAT_CUSTOM:
            raise ArchiveError('The archive is not in custom format')
        self.compression = r.bytes(1)[0]
        if self.compression not in (COMPRESSION_NONE, COMPRESSION_GZIP, COMPRESSION_ZSTD, COMPRESSION_LZ4):
            raise ArchiveError('Unknown archive compression')
        fields = [r.int() for _ in range(7)]
        self.created = fields
        self.dbname = r.string()
        self.remote_version = r.string()
        self.dump_version = r.string()
        self.version_tuple = (major, minor, rev)

    def _read_toc(self):
        r = self._r
        count = r.int()
        if count < 0 or count > 10_000_000:
            raise ArchiveError('The table of contents count is not plausible')
        for _ in range(count):
            dump_id = r.int()
            if dump_id <= 0:
                raise ArchiveError('Entry id %d out of range; the table of contents is corrupt' % dump_id)
            had_dumper = bool(r.int())
            table_oid = int(r.string() or 0)
            oid = int(r.string() or 0)
            tag = r.string()
            desc = r.string()
            section = r.int()
            entry = TocEntry(dump_id, tag, desc, section, catalog_tableoid=table_oid, catalog_oid=oid,
                             had_dumper=had_dumper)
            entry.defn = r.string() or ''
            entry.drop_stmt = r.string() or ''
            entry.copy_stmt = r.string() or ''
            entry.namespace = r.string() or ''
            entry.tablespace = r.string() or ''
            entry.tableam = r.string() or ''
            entry.relkind = r.int()
            entry.owner = r.string() or ''
            if r.string() == 'true':
                raise ArchiveError('Tables WITH OIDS are not supported')
            while True:
                item = r.string()
                if item is None:
                    break
                entry.dependencies.append(int(item))
            entry.data_state, entry.data_pos = r.offset()
            self.toc.append(entry)

    # ------------------------------------------------------------------- data
    def read_data(self, entry):
        """Return the uncompressed data of an entry as bytes (empty if it has none)."""
        if entry.data_state == OFFSET_NO_DATA:
            return b''
        if entry.data_state != OFFSET_SET:
            self._locate(entry)
        self.stream.seek(entry.data_pos)
        return b''.join(self._decompressed(entry))

    def iter_data(self, entry, size=CHUNK):
        """Yield the uncompressed data of an entry in pieces."""
        if entry.data_state == OFFSET_NO_DATA:
            return
        if entry.data_state != OFFSET_SET:
            self._locate(entry)
        self.stream.seek(entry.data_pos)
        yield from self._decompressed(entry, size)

    def _locate(self, entry):
        """An archive written without seek support has no offsets: scan the blocks."""
        raise ArchiveError('The archive has no data offsets (it was written to a pipe); '
                           'restore it from a regular file copy')

    def _decompressed(self, entry, size=CHUNK):
        r = self._r
        block = r.bytes(1)[0]
        if block != BLK_DATA:
            raise ArchiveError('Unexpected block type %d for entry %d' % (block, entry.dump_id))
        if r.int() != entry.dump_id:
            raise ArchiveError('Data block does not belong to entry %d' % entry.dump_id)
        if self.compression == COMPRESSION_GZIP:
            inflater = zlib.decompressobj()
            decode = inflater.decompress
        elif self.compression == COMPRESSION_ZSTD:
            from compression import zstd
            inflater = zstd.ZstdDecompressor()
            decode = inflater.decompress
        elif self.compression == COMPRESSION_NONE:
            decode = None
        else:
            raise ArchiveError('LZ4-compressed archives are not supported by this reader')
        while True:
            length = r.int()
            if length == 0:
                break
            if length < 0:
                raise ArchiveError('Negative data chunk length')
            chunk = r.bytes(length)
            piece = decode(chunk) if decode else chunk
            if piece:
                yield piece
        if self.compression == COMPRESSION_GZIP:
            tail = inflater.flush()
            if tail:
                yield tail
            if not inflater.eof:
                raise ArchiveError('Compressed data of entry %d ends early' % entry.dump_id)


# ---------------------------------------------------------------------- writer

def write_archive(path, entries, data_for, *, dbname, remote_version, dump_version, compression='gzip', level=6):
    """Write ``entries`` (list of :class:`TocEntry`) as a custom-format archive.

    ``data_for(entry)`` returns an iterable of ``bytes`` for entries with
    ``had_dumper``.  The table of contents is written twice (first with unset
    offsets, then in place with the real ones), as ``pg_dump`` does for a seekable
    file, so ``pg_restore`` can seek straight to each block and restore in parallel.
    """
    algorithm = {'none': COMPRESSION_NONE, 'gzip': COMPRESSION_GZIP}.get(compression)
    if algorithm is None:
        raise ArchiveError('Select none or gzip compression')
    originals = list(entries)
    entries = [dataclasses.replace(entry, dependencies=list(entry.dependencies)) for entry in originals]   # the caller's entries stay untouched
    for entry in entries:
        entry.data_state = OFFSET_NOT_SET if entry.had_dumper else OFFSET_NO_DATA
        entry.data_pos = 0
    with open(path, 'xb') as out:
        os.chmod(path, 0o600)
        out.write(MAGIC + bytes(VERSION) + bytes([INT_SIZE, OFF_SIZE, FORMAT_CUSTOM, algorithm]))
        now = time.localtime()
        for value in (now.tm_sec, now.tm_min, now.tm_hour, now.tm_mday, now.tm_mon - 1, now.tm_year - 1900,
                      max(now.tm_isdst, 0)):
            out.write(_int(value))
        out.write(_string(dbname) + _string(remote_version) + _string(dump_version))
        toc_position = out.tell()
        out.write(_toc_bytes(entries))
        for entry, original in zip(entries, originals):
            if not entry.had_dumper:
                continue
            entry.data_pos = out.tell()
            entry.data_state = OFFSET_SET
            out.write(bytes([BLK_DATA]) + _int(entry.dump_id))
            _write_stream(out, data_for(original), algorithm, level)
            out.write(_int(0))
        end = out.tell()
        out.seek(toc_position)
        again = _toc_bytes(entries)
        out.write(again)
        out.seek(end)
        out.flush()
        os.fsync(out.fileno())


def _write_stream(out, pieces, algorithm, level):
    deflater = zlib.compressobj(level) if algorithm == COMPRESSION_GZIP else None

    def emit(data):
        for start in range(0, len(data), CHUNK):
            part = data[start:start + CHUNK]
            out.write(_int(len(part)) + part)

    for piece in pieces:
        if not piece:
            continue
        data = deflater.compress(piece) if deflater else piece
        if data:
            emit(data)
    if deflater:
        data = deflater.flush()
        if data:
            emit(data)


def _toc_bytes(entries):
    out = io.BytesIO()
    out.write(_int(len(entries)))
    for entry in entries:
        out.write(_int(entry.dump_id) + _int(1 if entry.had_dumper else 0))
        out.write(_string(str(entry.catalog_tableoid)) + _string(str(entry.catalog_oid)))
        out.write(_string(entry.tag) + _string(entry.desc) + _int(entry.section))
        out.write(_string(entry.defn) + _string(entry.drop_stmt) + _string(entry.copy_stmt or None))
        out.write(_string(entry.namespace or None) + _string(entry.tablespace or None) + _string(entry.tableam or None))
        out.write(_int(entry.relkind) + _string(entry.owner or None) + _string('false'))
        for dependency in entry.dependencies:
            out.write(_string(str(dependency)))
        out.write(_string(None))
        out.write(_offset(entry.data_pos, entry.data_state))
    return out.getvalue()
