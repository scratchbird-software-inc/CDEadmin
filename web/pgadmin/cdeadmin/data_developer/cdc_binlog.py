##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Row changes from the binary log of MySQL and MariaDB, as capture events (docs/DATA_DEVELOPER.md DD-CDC).

The server's replication stream is read by ``providers/mysql_family/binlog_stream`` (no vendor tool). That module hands over events whole and does not decode the row images, so this one does:
the table map (the type of every column), the row events (insert, update, delete, in format 1 and 2) and each column type's own encoding. Nothing here talks to a server, so it is tested with
bytes.

What is decoded: integers (signed or unsigned as the table says), float, double, decimal, bit, year, date, time, datetime, timestamp (to the microsecond), char, varchar, text (in the column's
character set), enum and set. A column of any other type (binary, blob, JSON, spatial) is skipped by its length when the flow does not track it, and refused up front when it does.
"""

from __future__ import annotations

import datetime
import re
import struct
from typing import Any, Iterable, Mapping, Sequence

from .cdc_pglog import LogStop

# the types of a table map
DECIMAL, TINY, SHORT, LONG, FLOAT, DOUBLE, NULL, TIMESTAMP, LONGLONG, INT24, DATE, TIME, DATETIME, YEAR, NEWDATE, VARCHAR, BIT = range(0x11)
TIMESTAMP2, DATETIME2, TIME2 = 0x11, 0x12, 0x13
JSON, NEWDECIMAL, ENUM, SET, TINY_BLOB, MEDIUM_BLOB, LONG_BLOB, BLOB, VAR_STRING, STRING, GEOMETRY = 0xf5, 0xf6, 0xf7, 0xf8, 0xf9, 0xfa, 0xfb, 0xfc, 0xfd, 0xfe, 0xff

QUERY, ROTATE, XID, TABLE_MAP, TRANSACTION_PAYLOAD = 2, 4, 16, 19, 40
MARIADB_GTID = 162
GTID_EVENTS = {33, 34, 42, 162}
WRITE_ROWS, UPDATE_ROWS, DELETE_ROWS = {23, 30}, {24, 31}, {25, 32}
V2_ROWS = {30, 31, 32}
COMPRESSED_ROWS = {166, 167, 168, 169, 170, 171}
PARTIAL_UPDATE_ROWS = 39
ARTIFICIAL = 0x20                                                                                  # the flag of the rotate event the server invents to say which file this stream starts in

_META_ONE = {FLOAT, DOUBLE, JSON, TINY_BLOB, MEDIUM_BLOB, LONG_BLOB, BLOB, GEOMETRY, TIMESTAMP2, DATETIME2, TIME2}
_META_TWO = {VARCHAR, BIT, NEWDECIMAL, ENUM, SET, VAR_STRING, STRING}
_DIGITS_BYTES = (0, 1, 1, 2, 2, 3, 3, 4, 4, 4)

# which table-map types each information_schema data type may be written as: a difference means the table changed since the flow looked
_COMPATIBLE: dict[str, set[int]] = {
    'tinyint': {TINY}, 'smallint': {SHORT}, 'mediumint': {INT24}, 'int': {LONG}, 'integer': {LONG}, 'bigint': {LONGLONG}, 'float': {FLOAT}, 'double': {DOUBLE}, 'real': {DOUBLE},
    'decimal': {NEWDECIMAL, DECIMAL}, 'numeric': {NEWDECIMAL, DECIMAL}, 'date': {DATE, NEWDATE}, 'time': {TIME2, TIME}, 'datetime': {DATETIME2, DATETIME}, 'timestamp': {TIMESTAMP2, TIMESTAMP},
    'year': {YEAR}, 'char': {STRING}, 'varchar': {VARCHAR, VAR_STRING}, 'binary': {STRING}, 'varbinary': {VARCHAR, VAR_STRING}, 'tinytext': {BLOB, TINY_BLOB}, 'text': {BLOB},
    'mediumtext': {BLOB, MEDIUM_BLOB}, 'longtext': {BLOB, LONG_BLOB, JSON}, 'tinyblob': {BLOB, TINY_BLOB}, 'blob': {BLOB}, 'mediumblob': {BLOB, MEDIUM_BLOB}, 'longblob': {BLOB, LONG_BLOB},
    'enum': {ENUM}, 'set': {SET}, 'bit': {BIT}, 'json': {JSON, LONG_BLOB, BLOB}, 'geometry': {GEOMETRY}, 'point': {GEOMETRY}, 'linestring': {GEOMETRY}, 'polygon': {GEOMETRY}, 'multipoint': {GEOMETRY}, 'multilinestring': {GEOMETRY}, 'multipolygon': {GEOMETRY},
    'geometrycollection': {GEOMETRY}, 'geomcollection': {GEOMETRY}, 'uuid': {STRING}, 'inet4': {STRING}, 'inet6': {STRING},
}
_CODECS = {'utf8mb4': 'utf-8', 'utf8mb3': 'utf-8', 'utf8': 'utf-8', 'latin1': 'cp1252', 'ascii': 'ascii', 'utf16': 'utf-16-be', 'ucs2': 'utf-16-be', 'utf32': 'utf-32-be',
           'cp1250': 'cp1250', 'cp1251': 'cp1251', 'cp1252': 'cp1252', 'cp1256': 'cp1256', 'cp1257': 'cp1257', 'cp850': 'cp850', 'cp852': 'cp852', 'cp866': 'cp866', 'koi8r': 'koi8-r',
           'koi8u': 'koi8-u', 'greek': 'iso8859-7', 'hebrew': 'iso8859-8', 'latin2': 'iso8859-2', 'latin5': 'iso8859-9', 'latin7': 'iso8859-13', 'gbk': 'gbk', 'gb2312': 'gb2312',
           'gb18030': 'gb18030', 'big5': 'big5', 'sjis': 'shift_jis', 'cp932': 'cp932', 'ujis': 'euc_jp', 'eucjpms': 'euc_jp', 'euckr': 'euc_kr', 'tis620': 'tis-620'}
_UNSUPPORTED_TYPES = {'json', 'geometry', 'point', 'linestring', 'polygon', 'multipoint', 'multilinestring', 'multipolygon', 'geometrycollection', 'geomcollection', 'vector', 'uuid', 'inet4', 'inet6'}


# ---- the table map -------------------------------------------------------------------------------------------------------------------------------

def _lenenc(data: bytes, at: int) -> tuple[int, int]:
    first = data[at]
    if first < 251:
        return first, at + 1
    if first == 252:
        return int.from_bytes(data[at + 1:at + 3], 'little'), at + 3
    if first == 253:
        return int.from_bytes(data[at + 1:at + 4], 'little'), at + 4
    return int.from_bytes(data[at + 1:at + 9], 'little'), at + 9


def parse_table_map(body: bytes) -> dict[str, Any]:
    """``{table_id, schema, table, columns: [{type, size or length, ...}]}`` from the body of a table map event."""
    table_id = int.from_bytes(body[:6], 'little')
    at = 8
    size = body[at]
    schema = body[at + 1:at + 1 + size].decode('utf-8', 'replace')
    at += size + 2
    size = body[at]
    table = body[at + 1:at + 1 + size].decode('utf-8', 'replace')
    at += size + 2
    count, at = _lenenc(body, at)
    types = list(body[at:at + count])
    at += count
    meta_size, at = _lenenc(body, at)
    meta = body[at:at + meta_size]
    at += meta_size
    columns, m = [], 0
    for kind in types:
        width = 1 if kind in _META_ONE else 2 if kind in _META_TWO else 0
        raw = meta[m:m + width]
        m += width
        columns.append(_column(kind, raw))
    return {'table_id': table_id, 'schema': schema, 'table': table, 'columns': columns}


def _column(kind: int, raw: bytes) -> dict[str, Any]:
    column: dict[str, Any] = {'type': kind}
    if kind == STRING:
        first, second = raw[0], raw[1]
        real, length = (first | 0x30, second | (((first & 0x30) ^ 0x30) << 4)) if (first & 0x30) != 0x30 else (first, second)
        if real in (ENUM, SET):
            column.update(type=real, size=second)
        else:
            column.update(type=STRING, length=length)
    elif kind in (VARCHAR, VAR_STRING):
        column.update(type=VARCHAR, length=int.from_bytes(raw[:2], 'little'))
    elif kind == NEWDECIMAL:
        column.update(precision=raw[0], scale=raw[1])
    elif kind == BIT:
        column.update(bits=raw[1] * 8 + raw[0])
    elif kind in (TIMESTAMP2, DATETIME2, TIME2):
        column.update(fsp=raw[0])
    elif kind in (TINY_BLOB, MEDIUM_BLOB, LONG_BLOB, BLOB, JSON, GEOMETRY):
        column.update(prefix=raw[0])
    elif kind in (FLOAT, DOUBLE):
        column.update(width=raw[0])
    return column


def types_of(table_map: Mapping[str, Any]) -> list[int]:
    return [c['type'] for c in table_map['columns']]


def schema_matches(table_map: Mapping[str, Any], info: Sequence[Mapping[str, Any]]) -> dict[str, Any] | None:
    """``None`` when the table map is the table the flow looked at (the same columns in the same order and kinds), otherwise what differs."""
    columns = table_map['columns']
    if len(columns) != len(info):
        return {'columns': [c['name'] for c in info], 'now': len(columns), 'before': len(info)}
    for number, (column, item) in enumerate(zip(columns, info)):
        if column['type'] not in _COMPATIBLE.get(item['data_type'], set()):
            return {'column': item['name'], 'position': number + 1, 'was': item['data_type']}
    return None


# ---- the values ----------------------------------------------------------------------------------------------------------------------------------

def _signed(raw: bytes, unsigned: bool) -> int:
    return int.from_bytes(raw, 'little', signed=not unsigned)


def _decimal(raw: bytes, precision: int, scale: int) -> str:
    integers, fractions = precision - scale, scale
    int_full, int_rest = divmod(integers, 9)
    frac_full, frac_rest = divmod(fractions, 9)
    data = bytearray(raw)
    positive = bool(data[0] & 0x80)
    data[0] ^= 0x80
    if not positive:
        data = bytearray(b ^ 0xff for b in data)
    at = 0

    def take(width: int) -> int:
        nonlocal at
        value = int.from_bytes(data[at:at + width], 'big')
        at += width
        return value
    groups = []
    if int_rest:
        groups.append(take(_DIGITS_BYTES[int_rest]))
    for _ in range(int_full):
        groups.append(take(4))
    whole = ''.join(str(g) if i == 0 else '%09d' % g for i, g in enumerate(groups))
    whole = whole.lstrip('0') or '0'
    fraction = ''
    for _ in range(frac_full):
        fraction += '%09d' % take(4)
    if frac_rest:
        fraction += ('%0' + str(frac_rest) + 'd') % take(_DIGITS_BYTES[frac_rest])
    text = whole + ('.' + fraction if fraction else '')
    return ('-' if not positive and text.strip('0.') else '') + text


def _fraction(raw: bytes, fsp: int) -> int:
    if not fsp:
        return 0
    value = int.from_bytes(raw, 'big')
    return value * (10000 if fsp <= 2 else 100 if fsp <= 4 else 1)


def _datetime_text(year: int, month: int, day: int, hour: int, minute: int, second: int, micro: int, fsp: int) -> str:
    text = '%04d-%02d-%02d %02d:%02d:%02d' % (year, month, day, hour, minute, second)
    return text + ('.%06d' % micro)[:fsp + 1] if fsp else text


def _time2(raw: bytes, fsp: int) -> str:
    base = int.from_bytes(raw[:3], 'big') - 0x800000
    if fsp <= 2:
        frac = raw[3] if fsp else 0
        if fsp and base < 0 and frac:
            base, frac = base + 1, frac - 0x100
        packed = (base << 24) + frac * 10000
    elif fsp <= 4:
        frac = int.from_bytes(raw[3:5], 'big')
        if base < 0 and frac:
            base, frac = base + 1, frac - 0x10000
        packed = (base << 24) + frac * 100
    else:
        packed = int.from_bytes(raw[:6], 'big') - 0x800000000000
    negative = packed < 0
    packed = abs(packed)
    seconds, micro = packed >> 24, packed % (1 << 24)
    text = '%s%02d:%02d:%02d' % ('-' if negative else '', (seconds >> 12) % 1024, (seconds >> 6) % 64, seconds % 64)
    return text + ('.%06d' % micro)[:fsp + 1] if fsp else text


def _float32(raw: bytes) -> float:
    value = struct.unpack('<f', raw)[0]
    for digits in range(1, 10):
        shorter = float('%.*g' % (digits, value))
        if struct.unpack('<f', struct.pack('<f', shorter))[0] == value:
            return shorter
    return value


def decode_value(data: bytes, at: int, column: Mapping[str, Any], info: Mapping[str, Any]) -> tuple[Any, int]:
    """``(value, next offset)`` of one column of a row image."""
    kind = column['type']
    unsigned = bool(info.get('unsigned'))
    if kind == TINY:
        return _signed(data[at:at + 1], unsigned), at + 1
    if kind == SHORT:
        return _signed(data[at:at + 2], unsigned), at + 2
    if kind == INT24:
        raw = data[at:at + 3]
        value = int.from_bytes(raw, 'little')
        return (value - (1 << 24) if not unsigned and value >= 1 << 23 else value), at + 3
    if kind == LONG:
        return _signed(data[at:at + 4], unsigned), at + 4
    if kind == LONGLONG:
        return _signed(data[at:at + 8], unsigned), at + 8
    if kind == FLOAT:
        return _float32(data[at:at + 4]), at + 4
    if kind == DOUBLE:
        return struct.unpack('<d', data[at:at + 8])[0], at + 8
    if kind == YEAR:
        return (1900 + data[at] if data[at] else 0), at + 1
    if kind in (DATE, NEWDATE):
        value = int.from_bytes(data[at:at + 3], 'little')
        return '%04d-%02d-%02d' % (value >> 9, (value >> 5) & 15, value & 31), at + 3
    if kind == TIME:
        value = int.from_bytes(data[at:at + 3], 'little', signed=True)
        sign, value = ('-' if value < 0 else ''), abs(value)
        return '%s%02d:%02d:%02d' % (sign, value // 10000, value // 100 % 100, value % 100), at + 3
    if kind == DATETIME:
        value = int.from_bytes(data[at:at + 8], 'little')
        day, clock = divmod(value, 1000000)
        return _datetime_text(day // 10000, day // 100 % 100, day % 100, clock // 10000, clock // 100 % 100, clock % 100, 0, 0), at + 8
    if kind == TIMESTAMP:
        return _timestamp(int.from_bytes(data[at:at + 4], 'little'), 0, 0), at + 4
    if kind == TIMESTAMP2:
        fsp = column['fsp']
        width = 4 + (fsp + 1) // 2
        return _timestamp(int.from_bytes(data[at:at + 4], 'big'), _fraction(data[at + 4:at + width], fsp), fsp), at + width
    if kind == DATETIME2:
        fsp = column['fsp']
        width = 5 + (fsp + 1) // 2
        packed = int.from_bytes(data[at:at + 5], 'big') - 0x8000000000
        ymd, hms = packed >> 17, packed % (1 << 17)
        ym = ymd >> 5
        return _datetime_text(ym // 13, ym % 13, ymd % 32, hms >> 12, (hms >> 6) % 64, hms % 64, _fraction(data[at + 5:at + width], fsp), fsp), at + width
    if kind == TIME2:
        fsp = column['fsp']
        width = 3 + (fsp + 1) // 2
        return _time2(data[at:at + width], fsp), at + width
    if kind == NEWDECIMAL:
        precision, scale = column['precision'], column['scale']
        integers, fractions = divmod(precision - scale, 9), divmod(scale, 9)
        width = integers[0] * 4 + _DIGITS_BYTES[integers[1]] + fractions[0] * 4 + _DIGITS_BYTES[fractions[1]]
        return _decimal(data[at:at + width], precision, scale), at + width
    if kind == BIT:
        width = (column['bits'] + 7) // 8
        return int.from_bytes(data[at:at + width], 'big'), at + width
    if kind == ENUM:
        width = column['size']
        index = int.from_bytes(data[at:at + width], 'little')
        values = info.get('values') or []
        return ('' if index == 0 else values[index - 1] if index <= len(values) else None), at + width
    if kind == SET:
        width = column['size']
        mask = int.from_bytes(data[at:at + width], 'little')
        values = info.get('values') or []
        return ','.join(v for i, v in enumerate(values) if mask >> i & 1), at + width
    if kind in (STRING, VARCHAR):
        wide = column['length'] > 255
        size = int.from_bytes(data[at:at + (2 if wide else 1)], 'little')
        start = at + (2 if wide else 1)
        return _text(data[start:start + size], info), start + size
    if kind in (TINY_BLOB, MEDIUM_BLOB, LONG_BLOB, BLOB, JSON, GEOMETRY):
        width = column['prefix']
        size = int.from_bytes(data[at:at + width], 'little')
        start = at + width
        if kind == BLOB and info.get('text'):
            return _text(data[start:start + size], info), start + size
        return None, start + size                                                                       # not kept: the flow refused to track a column like this
    raise LogStop('A column of an unknown binary-log type (%d) cannot be read.' % kind)


def _timestamp(seconds: int, micro: int, fsp: int) -> str:
    if not seconds:
        return _datetime_text(0, 0, 0, 0, 0, 0, 0, fsp)
    moment = datetime.datetime(1970, 1, 1) + datetime.timedelta(seconds=seconds)
    return _datetime_text(moment.year, moment.month, moment.day, moment.hour, moment.minute, moment.second, micro, fsp)


def _text(raw: bytes, info: Mapping[str, Any]) -> str:
    codec = info.get('codec') or 'utf-8'
    return raw.decode(codec, 'replace')


# ---- the column information ---------------------------------------------------------------------------------------------------------------------

def column_info(rows: Iterable[Sequence[Any]]) -> list[dict[str, Any]]:
    """The table's columns from ``information_schema.columns`` (name, data_type, column_type, character_set_name), in the table's order."""
    out = []
    for name, data_type, column_type, charset, *_ in rows:
        name, data_type, column_type = _s(name), _s(data_type).lower(), _s(column_type)
        item: dict[str, Any] = {'name': name, 'data_type': data_type, 'type': column_type, 'unsigned': 'unsigned' in column_type.lower()}
        if charset:
            item['charset'] = _s(charset).lower()
            item['codec'] = _CODECS.get(item['charset'])
        if data_type in ('enum', 'set'):
            inner = column_type[column_type.index('(') + 1:column_type.rindex(')')]
            item['values'] = [v.replace("''", "'").replace('\\\\', '\\') for v in re.findall(r"'((?:[^']|'')*)'", inner)]
        if data_type in ('tinytext', 'text', 'mediumtext', 'longtext'):
            item['text'] = True
        out.append(item)
    return out


def _s(value: Any) -> str:
    return value.decode('utf-8', 'replace') if isinstance(value, (bytes, bytearray)) else str(value)


def unknown_type(info: Sequence[Mapping[str, Any]]) -> str | None:
    """Why a table cannot be followed at all: a column of a type this reader does not know how to place in the log (even a column the flow leaves out must be stepped over exactly)."""
    for c in info:
        if c['data_type'] not in _COMPATIBLE:
            return 'The column %s is of type %s, which the log reader does not know. Compare the table instead.' % (c['name'], c['data_type'])
    return None


def tracked_refusal(info: Sequence[Mapping[str, Any]], names: Sequence[str]) -> str | None:
    """Why a tracked column cannot be followed in the log, or ``None``."""
    by = {c['name']: c for c in info}
    for name in names:
        c = by[name]
        if c['data_type'] in _UNSUPPORTED_TYPES or c['data_type'].endswith(('blob', 'binary')):
            return 'The column %s holds binary or structured data that a capture flow does not keep. Leave it out of the columns.' % name
        if c.get('charset') and not c.get('codec'):
            return 'The column %s uses the character set %s, which a log flow cannot read. Compare the table instead, or leave the column out.' % (name, c['charset'])
        if c['data_type'] in ('char', 'varchar', 'tinytext', 'text', 'mediumtext', 'longtext', 'enum', 'set') and c.get('charset') == 'binary':
            return 'The column %s is binary text. Leave it out of the columns.' % name
    return None


# ---- row events ----------------------------------------------------------------------------------------------------------------------------------

def _bits(data: bytes, at: int, count: int) -> tuple[list[bool], int]:
    size = (count + 7) // 8
    raw = data[at:at + size]
    return [bool(raw[i // 8] >> (i % 8) & 1) for i in range(count)], at + size


def decode_rows(kind: int, body: bytes, table_map: Mapping[str, Any], info: Sequence[Mapping[str, Any]], names: Sequence[str]) -> list[tuple[str, dict | None, dict | None]]:
    """``[(op, before, after)]`` of a row event of the table: the tracked columns of every row, or a ``LogStop`` for an image that lacks one."""
    at = 6 + 2
    if kind in V2_ROWS:
        at += int.from_bytes(body[at:at + 2], 'little')
    count, at = _lenenc(body, at)
    present, at = _bits(body, at, count)
    after_present = None
    if kind in UPDATE_ROWS:
        after_present, at = _bits(body, at, count)
    columns = table_map['columns']
    tracked = set(names)
    missing = [info[i]['name'] for i in range(count) if info[i]['name'] in tracked and not (present[i] and (after_present is None or after_present[i]))]
    if missing:
        raise LogStop('The server does not log the whole row (binlog_row_image is not FULL), so the flow cannot keep %s. Set binlog_row_image to FULL and set the log up again.' % missing[0],
                      {'row_image': 'not full'})
    out: list[tuple[str, dict | None, dict | None]] = []

    def image(at: int, mask: Sequence[bool]) -> tuple[dict[str, Any], int]:
        used = [i for i in range(count) if mask[i]]
        nulls, at = _bits(body, at, len(used))
        values: dict[str, Any] = {}
        for slot, i in enumerate(used):
            if nulls[slot]:
                value = None
            else:
                value, at = decode_value(body, at, columns[i], info[i])
            if info[i]['name'] in tracked:
                values[info[i]['name']] = value
        return values, at
    while at < len(body):
        if kind in WRITE_ROWS:
            row, at = image(at, present)
            out.append(('insert', None, row))
        elif kind in DELETE_ROWS:
            row, at = image(at, present)
            out.append(('delete', row, None))
        else:
            old, at = image(at, present)
            new, at = image(at, after_present or present)
            out.append(('update', old, new))
    return out


def rows_table_id(body: bytes) -> int:
    return int.from_bytes(body[:6], 'little')


_DDL = re.compile(r'^\s*(?:/\*.*?\*/\s*)*(alter|drop|truncate|rename|create\s+(?:or\s+replace\s+)?(?:unique\s+|fulltext\s+|spatial\s+)?index)\b', re.I | re.S)


_STATEMENT = re.compile(r'^\s*(?:/\*.*?\*/\s*)*(insert|update|delete|replace|load\s+data)\b', re.I | re.S)


def _names(sql: str, table: str) -> bool:
    return re.search(r'(?<![\w$])`?%s`?(?![\w$])' % re.escape(table), sql, re.I) is not None


def stops_for(sql: str, schema: str, table: str) -> bool:
    """Whether a statement of the log changes the watched table's shape (so the flow cannot go on): any alter, drop, truncate, rename that names the table."""
    if not _DDL.match(sql):
        return False
    return _names(sql, table)


def events_from(stream: Iterable[Any], *, start: tuple[str, int], schema: str, table: str, info: Sequence[Mapping[str, Any]], names: Sequence[str], key: Sequence[str],
                limit: int = 20000, scan_limit: int = 500000) -> tuple[list[dict[str, Any]], tuple[str, int], int, bool]:
    """``(events, (file, position) after the last whole transaction, transactions kept, more)`` from a stream of decoded binary-log events.

    Only whole transactions count: the position moves at a commit, never inside a transaction, so a pass that ends part way reads the rest next time. A change of the table's shape (an
    alter, a drop, a truncate, a table map that is no longer the table) raises ``LogStop``.
    """
    from ..providers.mysql_family.binlog_format import decode_query, decode_rotate
    events: list[dict[str, Any]] = []
    file_name, position = start
    pending: list[dict[str, Any]] = []
    maps: dict[int, dict[str, Any]] = {}
    inside = False
    kept, more = 0, False
    lower = table.lower()
    scanned = 0
    for event in stream:
        scanned += 1
        if scanned > scan_limit and not inside:                                                      # a long quiet stretch of other tables: end the pass at a boundary and go on next time
            more = True
            break
        code = event.type_code
        if code == ROTATE:
            rotate = decode_rotate(event)
            if event.flags & ARTIFICIAL or not inside:
                file_name = rotate['name']
                position = rotate['position'] if not event.flags & ARTIFICIAL else position
            continue
        if code in GTID_EVENTS:                                                                         # a group begins here. MySQL then writes BEGIN; MariaDB writes none for a transaction that is not a lone statement
            inside, pending, maps = code == MARIADB_GTID and not event.body[12] & 1, [], {}
            continue
        if code == TRANSACTION_PAYLOAD:
            raise LogStop('The server compresses its transactions (binlog_transaction_compression), which a log flow cannot read. Turn that off and set the log up again.', {'compression': True})
        if code == QUERY:
            sql = _s(decode_query(event)['sql']).strip()
            word = sql.upper()
            if word == 'BEGIN':
                inside, pending, maps = True, [], {}
            elif word in ('COMMIT', 'ROLLBACK'):
                if word == 'COMMIT' and inside:
                    events.extend(pending)
                    kept += 1
                inside, pending, maps = False, [], {}
                position = event.end_position
            elif word.startswith('XA START'):
                inside, pending, maps = True, [], {}
            elif word.startswith('XA END'):
                if pending:
                    raise LogStop('A transaction of the table was made as an XA transaction, which a log flow cannot follow whole. The flow stopped: set the log up again once the sink matches.', {'xa': True})
                inside, pending, maps = False, [], {}
                position = event.end_position
            elif word.startswith('XA '):
                position = event.end_position
            elif _STATEMENT.match(sql) and _names(sql, table):
                raise LogStop('The server logged a statement, not rows (a session set binlog_format to STATEMENT or MIXED), so the flow cannot know what it changed. The flow stopped: set the log up again once the sink matches.',
                              {'statement': True})
            elif stops_for(sql, schema, table):
                raise LogStop('The table was changed by a statement of the log (%s). The flow stopped: set the log up again once the sink matches.' % sql.split(None, 1)[0].lower(),
                              {'statement': sql.split(None, 1)[0].lower()})
            elif not inside:
                position = event.end_position
        elif code == XID:
            if inside:
                events.extend(pending)
                kept += 1
            inside, pending, maps = False, [], {}
            position = event.end_position
            if len(events) >= limit:
                more = True
                break
        elif code == TABLE_MAP:
            parsed = parse_table_map(event.body)
            if parsed['schema'].lower() == schema.lower() and parsed['table'].lower() == lower:
                difference = schema_matches(parsed, info)
                if difference:
                    raise LogStop("The table's columns changed.", difference)
                maps[parsed['table_id']] = parsed
        elif code in COMPRESSED_ROWS:
            if rows_table_id(event.body) in maps:
                raise LogStop('The server compresses the rows it logs (log_bin_compress), which a log flow cannot read. Turn that off and set the log up again.', {'compression': True})
        elif code in WRITE_ROWS | UPDATE_ROWS | DELETE_ROWS:
            parsed = maps.get(rows_table_id(event.body))
            if parsed is None:
                continue
            if not inside:
                raise LogStop('Rows of the table were logged outside a transaction (a table that is not transactional, or an XA transaction), so a log flow cannot keep them whole. Compare the table instead.', {'outside': True})
            for op, old, new in decode_rows(code, event.body, parsed, info, names):
                pending.extend(_events(op, old, new, key))
        elif code == PARTIAL_UPDATE_ROWS and rows_table_id(event.body) in maps:
            raise LogStop('The server logs partial JSON updates, which a log flow cannot read. Set binlog_row_value_options to empty and set the log up again.', {'partial': True})
    return events, (file_name, position), kept, more


def _events(op: str, old: dict | None, new: dict | None, key: Sequence[str]) -> list[dict[str, Any]]:
    if op == 'insert':
        return [{'kind': 'insert', 'key': [new[k] for k in key], 'before': None, 'after': new}]
    if op == 'delete':
        return [{'kind': 'delete', 'key': [old[k] for k in key], 'before': old, 'after': None}]
    old_key, new_key = [old[k] for k in key], [new[k] for k in key]
    if old_key != new_key:
        return [{'kind': 'delete', 'key': old_key, 'before': old, 'after': None}, {'kind': 'insert', 'key': new_key, 'before': None, 'after': new}]
    return [{'kind': 'update', 'key': new_key, 'before': old, 'after': new}]
