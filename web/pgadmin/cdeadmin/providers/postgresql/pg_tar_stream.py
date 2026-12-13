"""Push-style tar extraction and codec adapters for streamed base backups.

The server sends each archive as chunks.  `TarExtractor` consumes chunks and
creates files under a root, refusing any member that would leave it.  Symbolic
links are accepted only as `pg_tblspc/<oid>` and their target comes from the
caller (the mapped tablespace directory), never from the archive.
"""
import os
import re
import zlib


class TarError(ValueError):
    """An archive member is malformed or unsafe."""


BLOCK = 512


def _number(field):
    if field and field[0] & 0x80:                    # base-256 for very large sizes
        value = field[0] & 0x7F
        for byte in field[1:]:
            value = (value << 8) | byte
        return value
    text = bytes(field).split(b'\0')[0].strip()
    try:
        return int(text, 8) if text else 0
    except ValueError:
        raise TarError('Archive header has an invalid number') from None


def _text(field):
    return bytes(field).split(b'\0')[0].decode('utf8', 'surrogateescape')


class Decoder:
    """Streaming decompressor; `method` is none, gzip, lz4 or zstd."""

    def __init__(self, method):
        self.method = method
        if method == 'gzip':
            self._d = zlib.decompressobj(16 + zlib.MAX_WBITS)
        elif method == 'lz4':
            import lz4.frame
            self._d = lz4.frame.LZ4FrameDecompressor()
        elif method == 'zstd':
            from compression.zstd import ZstdDecompressor
            self._d = ZstdDecompressor()
        elif method == 'none':
            self._d = None
        else:
            raise TarError('Unknown archive compression ' + str(method))

    def feed(self, data):
        if self._d is None:
            return data
        if self.method == 'gzip':
            out = []
            while data:
                out.append(self._d.decompress(data))
                data = self._d.unused_data
                if data:                        # concatenated members
                    self._d = zlib.decompressobj(16 + zlib.MAX_WBITS)
            return b''.join(out)
        return self._d.decompress(data)

    def finish(self):
        if self.method == 'gzip' and not self._d.eof:
            raise TarError('Compressed archive ended early')
        if self.method == 'zstd' and not self._d.eof:
            raise TarError('Compressed archive ended early')


class Encoder:
    """Streaming compressor for client-side compression of tar archives."""

    def __init__(self, method, level=None):
        self.method = method
        if method == 'gzip':
            self._e = zlib.compressobj(-1 if level is None else level, zlib.DEFLATED, 16 + zlib.MAX_WBITS)
        elif method == 'lz4':
            import lz4.frame
            self._lz4 = lz4.frame
            self._e = None
            self._level = 0 if level is None else level
            self._started = False
        elif method == 'zstd':
            from compression.zstd import ZstdCompressor
            self._e = ZstdCompressor(level=level) if level is not None else ZstdCompressor()
        elif method == 'none':
            self._e = None
        else:
            raise TarError('Unknown archive compression ' + str(method))

    def feed(self, data):
        if self.method == 'lz4':
            if not self._started:
                self._ctx = self._lz4.LZ4FrameCompressor(compression_level=self._level)
                self._started = True
                return self._ctx.begin() + self._ctx.compress(data)
            return self._ctx.compress(data)
        return data if self._e is None else self._e.compress(data)

    def finish(self):
        if self.method == 'lz4':
            if not self._started:
                self._ctx = self._lz4.LZ4FrameCompressor(compression_level=self._level)
                return self._ctx.begin() + self._ctx.flush()
            return self._ctx.flush()
        if self.method == 'gzip':
            return self._e.flush()
        if self.method == 'zstd':
            from compression.zstd import ZstdCompressor
            return self._e.flush(ZstdCompressor.FLUSH_FRAME)
        return b''


class TarExtractor:
    def __init__(self, root, *, links=None, record=None):
        """`links` maps a `pg_tblspc` member name to the directory it must point at."""
        self.root = os.path.realpath(root)
        os.makedirs(self.root, mode=0o700, exist_ok=True)
        self.links = dict(links or {})
        self.record = record if record is not None else []
        self.files = 0
        self.bytes = 0
        self._buffer = bytearray()
        self._header = None
        self._remaining = 0
        self._pad = 0
        self._stream = None
        self._name = None
        self._pax = {}
        self._long_name = None
        self._long_link = None
        self.finished = False
        self.written = []

    # -- path safety ------------------------------------------------------
    def _target(self, name):
        name = name.replace('\\', '/') if os.sep == '\\' else name
        while name.startswith('./'):
            name = name[2:]
        name = name.rstrip('/')
        if not name or name == '.':
            return self.root
        if name.startswith('/') or '\0' in name or any(part in ('..', '') for part in name.split('/')):
            raise TarError('Archive member name is not a safe relative path')
        path = os.path.join(self.root, *name.split('/'))
        parent = os.path.realpath(os.path.dirname(path))
        if parent != self.root and not parent.startswith(self.root + os.sep):
            raise TarError('Archive member would be written outside its directory')
        return path

    # -- consumption ------------------------------------------------------
    def feed(self, data):
        self._buffer += data
        while True:
            if self._stream is not None or self._remaining and self._header is not None:
                if not self._buffer:
                    return
                take = min(self._remaining, len(self._buffer))
                chunk = bytes(self._buffer[:take])
                del self._buffer[:take]
                self._remaining -= take
                self.bytes += take
                self._consume_body(chunk)
                if self._remaining:
                    return
                self._end_member()
                continue
            if self._pad:
                skip = min(self._pad, len(self._buffer))
                del self._buffer[:skip]
                self._pad -= skip
                if self._pad:
                    return
            if len(self._buffer) < BLOCK:
                return
            block = bytes(self._buffer[:BLOCK])
            del self._buffer[:BLOCK]
            if block == b'\0' * BLOCK:
                self.finished = True
                continue
            self.finished = False
            self._begin_member(block)

    def _begin_member(self, block):
        size = _number(block[124:136])
        kind = block[156:157] or b'0'
        name = _text(block[0:100])
        prefix = _text(block[345:500]) if block[257:262] == b'ustar' else ''
        if prefix:
            name = prefix + '/' + name
        stored = (block[148:156]).split(b'\0')[0].strip()
        calculated = sum(block[:148]) + 8 * 32 + sum(block[156:])
        try:
            if int(stored or b'0', 8) != calculated:
                raise TarError('Archive header checksum is wrong')
        except ValueError:
            raise TarError('Archive header checksum is wrong') from None
        self._header = {'name': self._long_name or self._pax.get('path') or name, 'kind': kind, 'size': self._pax.get('size') or size,
                        'mode': _number(block[100:108]) & 0o7777, 'mtime': _number(block[136:148]),
                        'link': self._long_link or self._pax.get('linkpath') or _text(block[157:257])}
        if kind in (b'x', b'g', b'L', b'K'):
            self._meta = bytearray()
        else:
            self._long_name = self._long_link = None
            self._pax = {}
        self._remaining = int(self._header['size']) if kind not in (b'2', b'1', b'5') else 0
        self._pad = (-self._remaining) % BLOCK
        self._stream = None
        h = self._header
        if kind in (b'0', b'7'):
            path = self._target(h['name'])
            os.makedirs(os.path.dirname(path), mode=0o700, exist_ok=True)
            if os.path.islink(path):
                raise TarError('Archive member targets a symbolic link')
            self._stream = open(path, 'wb')
            self._name = path
            self._remaining = int(h['size'])
            self._pad = (-self._remaining) % BLOCK
            if not self._remaining:
                self._end_member()
        elif kind == b'5':
            path = self._target(h['name'])
            os.makedirs(path, mode=0o700, exist_ok=True)
            os.chmod(path, h['mode'] or 0o700)
            self._header = None
        elif kind == b'2':
            self._link(h)
            self._header = None
        elif kind in (b'x', b'g', b'L', b'K'):
            if not self._remaining:
                self._end_member()
        else:
            raise TarError('Archive member kind %r is not accepted' % kind)

    def _consume_body(self, chunk):
        if self._stream is not None:
            self._stream.write(chunk)
        elif self._header and self._header['kind'] in (b'x', b'g', b'L', b'K'):
            self._meta += chunk

    def _end_member(self):
        h = self._header
        if self._stream is not None:
            self._stream.flush()
            self._stream.close()
            self._stream = None
            os.chmod(self._name, h['mode'] & 0o777 or 0o600)
            try:
                os.utime(self._name, (h['mtime'], h['mtime']))
            except OSError:
                pass
            self.files += 1
            self.written.append(self._name)
        elif h and h['kind'] in (b'x', b'g'):
            if h['kind'] == b'x':
                self._pax = self._parse_pax(bytes(self._meta))
        elif h and h['kind'] == b'L':
            self._long_name = bytes(self._meta).split(b'\0')[0].decode('utf8', 'surrogateescape')
        elif h and h['kind'] == b'K':
            self._long_link = bytes(self._meta).split(b'\0')[0].decode('utf8', 'surrogateescape')
        self._header = None
        self._remaining = 0

    @staticmethod
    def _parse_pax(data):
        result = {}
        while data:
            space = data.index(b' ')
            length = int(data[:space])
            record = data[space + 1:length - 1].decode('utf8', 'surrogateescape')
            key, _, value = record.partition('=')
            result[key] = int(value) if key == 'size' else value
            data = data[length:]
        return result

    def _link(self, header):
        name = header['name'].replace('./', '', 1) if header['name'].startswith('./') else header['name']
        name = name.rstrip('/')
        if not re.fullmatch(r'pg_tblspc/[0-9]+', name):
            raise TarError('Archive symbolic link %r is not a tablespace link' % name)
        if name not in self.links:
            raise TarError('Tablespace link %s has no mapped directory' % name)
        path = self._target(name)
        os.makedirs(os.path.dirname(path), mode=0o700, exist_ok=True)
        if os.path.lexists(path):
            os.unlink(path)
        os.symlink(self.links[name], path)
        self.record.append((name, self.links[name]))

    def close(self):
        if self._stream is not None:
            self._stream.close()
            self._stream = None
        if self._remaining or self._buffer:
            raise TarError('Archive ended inside a member')
