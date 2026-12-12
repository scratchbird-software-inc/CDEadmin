##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Read a Firebird database file's ODS version from its header page (UT-02).

Replaces ``gstat -h``. Layout (ods.h, little endian): byte 0 page type (1 is
the header page); 16 page size; 18 ODS version with bit 15 set for Firebird;
64 ODS minor version. Checked against ``gstat -h`` for ODS 12.0, 13.0, 13.1.
"""

from __future__ import annotations

from pathlib import Path
import stat
import struct

HEADER_BYTES = 128
FIREBIRD_FLAG = 0x8000


class OdsError(ValueError):
    pass


def read_ods(path):
    """Return ``{'major', 'minor', 'page_size'}`` for the database file ``path``."""
    target = Path(path)
    try:
        info = target.lstat()
    except OSError:
        raise OdsError('Database file does not exist') from None
    if stat.S_ISLNK(info.st_mode):
        raise OdsError('Database file must not be a symbolic link')
    if not stat.S_ISREG(info.st_mode):
        raise OdsError('Database path is not a regular file')
    with target.open('rb') as handle:
        header = handle.read(HEADER_BYTES)
    if len(header) < HEADER_BYTES:
        raise OdsError('File is too short to be a Firebird database')
    if header[0] != 1:
        raise OdsError('File does not start with a Firebird header page')
    page_size, version = struct.unpack_from('<HH', header, 16)
    if not version & FIREBIRD_FLAG:
        if version & 0xFF == 0x80:
            raise OdsError('Database has the other byte order; restore it from a backup')
        raise OdsError('File is not a Firebird database (no Firebird ODS flag)')
    if page_size < 1024 or page_size > 32768 or page_size & (page_size - 1):
        raise OdsError('Header page size is not a Firebird page size')
    return {
        'major': version & ~FIREBIRD_FLAG,
        'minor': struct.unpack_from('<H', header, 64)[0],
        'page_size': page_size,
    }
