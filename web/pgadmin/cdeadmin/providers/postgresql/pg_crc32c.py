"""CRC-32C (Castagnoli) as used by PostgreSQL WAL records and backup manifests.

Pure Python with a slicing-by-8 table.  A compiled module (`crc32c` or
`google_crc32c`) is used when installed; the result is identical.  The pure
form is slow (a few MB/s), which matters only for the optional CRC32C manifest
checksum on very large files; WAL record checks touch little data.
"""
import struct
import sys

_POLY = 0x82F63B78


def _tables():
    first = []
    for index in range(256):
        value = index
        for _ in range(8):
            value = (value >> 1) ^ _POLY if value & 1 else value >> 1
        first.append(value)
    tables = [first]
    for _ in range(7):
        previous = tables[-1]
        tables.append([(entry >> 8) ^ first[entry & 0xFF] for entry in previous])
    return tables


_T = _tables()
_T0, _T1, _T2, _T3, _T4, _T5, _T6, _T7 = _T
_EIGHT = struct.Struct('<Q')

try:
    from crc32c import crc32c as _fast  # type: ignore
except ImportError:
    try:
        from google_crc32c import extend as _extend  # type: ignore
        _fast = lambda data, value=0: _extend(value, bytes(data))
    except ImportError:
        _fast = None


def crc32c(data, value=0):
    """Return the CRC-32C of `data`, continuing from `value` (0 to start)."""
    if _fast is not None:
        return _fast(bytes(data), value) & 0xFFFFFFFF
    crc = value ^ 0xFFFFFFFF
    view = memoryview(data).cast('B')
    length = len(view)
    position = 0
    stop = length - (length % 8)
    while position < stop:
        word = _EIGHT.unpack_from(view, position)[0] ^ crc
        crc = (_T7[word & 0xFF] ^ _T6[(word >> 8) & 0xFF] ^ _T5[(word >> 16) & 0xFF] ^ _T4[(word >> 24) & 0xFF] ^
               _T3[(word >> 32) & 0xFF] ^ _T2[(word >> 40) & 0xFF] ^ _T1[(word >> 48) & 0xFF] ^ _T0[(word >> 56) & 0xFF])
        position += 8
    while position < length:
        crc = _T0[(crc ^ view[position]) & 0xFF] ^ (crc >> 8)
        position += 1
    return crc ^ 0xFFFFFFFF


class Crc32c:
    """`hashlib`-style incremental CRC-32C (digest: the four result bytes in machine order, as PostgreSQL writes them in a manifest)."""
    name = 'crc32c'

    def __init__(self):
        self.value = 0

    def update(self, data):
        self.value = crc32c(data, self.value)

    def hexdigest(self):
        # PostgreSQL stores the 32-bit result in machine byte order and hex-encodes those bytes.
        return self.value.to_bytes(4, sys.byteorder).hex()
