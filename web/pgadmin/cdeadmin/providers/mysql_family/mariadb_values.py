"""Exact browser values from the native MariaDB connector."""
import base64
import binascii
from collections.abc import Mapping
from decimal import Decimal, InvalidOperation
import math
import re
from pgadmin.cdeadmin.sdk import RelationalClientError

SAFE_INTEGER = (1 << 53) - 1


class ExactTemporalConnectorRequired(RelationalClientError):
    """No SQL is executed when the required native extension is absent."""


def value(item):
    if item is None or isinstance(item, (str, bool)):
        return item
    if isinstance(item, int):
        return item if abs(item) <= SAFE_INTEGER else str(item)
    if isinstance(item, Decimal):
        return str(item)
    if isinstance(item, float):
        if not math.isfinite(item):
            raise RelationalClientError('MariaDB nonfinite result is invalid')
        return repr(item)
    if isinstance(item, (bytes, bytearray)):
        return {'encoding': 'base64',
                'data': base64.b64encode(item).decode('ascii'),
                'byte_length': len(item)}
    raise RelationalClientError(
        'MariaDB result requires exact native decoding')


def _type_names():
    """The connector's field type names by code (``FIELD_TYPE``). The DB-API description gives only the code, and the editor matches names (the
    language profile's ``result_geometry.native_types``, for example), so a code is named here; one the connector does not name stays its number."""
    try:
        from mariadb.constants import FIELD_TYPE
    except ImportError:  # no connector, no result to describe
        return {}
    return {getattr(FIELD_TYPE, key): key for key in dir(FIELD_TYPE) if key.isupper() and isinstance(getattr(FIELD_TYPE, key), int)}


_INTEGERS = {'TINY': 'TINYINT', 'SHORT': 'SMALLINT', 'INT24': 'MEDIUMINT', 'LONG': 'INT', 'LONGLONG': 'BIGINT'}
_TEMPORAL = {'TIME': 'TIME', 'TIME2': 'TIME', 'DATETIME': 'DATETIME', 'DATETIME2': 'DATETIME', 'TIMESTAMP': 'TIMESTAMP', 'TIMESTAMP2': 'TIMESTAMP'}


def ddl_type(type_name, **description):
    """The column type DDL would write for a result column, from what the connector reports, or ``None`` when it cannot be told.

    The description holds the type code, the length in characters (``display_size``) or bytes (``internal_size``), the precision and scale of a decimal and
    the flags and character set; it does not hold the values of an ENUM or SET, so those are written as text with a comment. A result column is
    not a table column: ``UUID`` and ``INET6`` read as CHAR, and a display width of an integer is not reported."""
    try:
        return _ddl_type(type_name, **description)
    except (TypeError, ValueError):    # a description without the sizes a type needs
        return None


def _ddl_type(type_name, *, display_size, internal_size, precision, scale, decimals, flags, charset):
    unsigned = bool(flags and flags & 32)
    binary = charset == 63
    if type_name in _INTEGERS:
        return _INTEGERS[type_name] + (' UNSIGNED' if unsigned else '')
    if type_name == 'BIT':
        return 'BIT(%d)' % internal_size
    if type_name in ('DECIMAL', 'NEWDECIMAL'):
        # the precision is reported only when the scale is not 0; the length is the digits, a sign when signed and a point when there is a scale
        digits = internal_size - (1 if scale else 0) - (0 if unsigned else 1)
        return 'DECIMAL(%d,%d)%s' % (digits, scale, ' UNSIGNED' if unsigned else '')
    if type_name in ('FLOAT', 'DOUBLE'):
        return type_name + (' UNSIGNED' if unsigned else '')
    if type_name in ('DATE', 'NEWDATE', 'YEAR'):
        return 'DATE' if type_name != 'YEAR' else 'YEAR'
    if type_name in _TEMPORAL:
        return _TEMPORAL[type_name] + ('(%d)' % decimals if decimals else '')
    if type_name in ('STRING', 'VAR_STRING', 'VARCHAR'):
        if flags and flags & 256:
            return 'TEXT /* ENUM: its values are not in a result */'
        if flags and flags & 2048:
            return 'TEXT /* SET: its values are not in a result */'
        fixed = type_name == 'STRING'
        if binary:
            return ('BINARY(%d)' if fixed else 'VARBINARY(%d)') % internal_size
        return ('CHAR(%d)' if fixed else 'VARCHAR(%d)') % display_size
    if type_name in ('TINY_BLOB', 'MEDIUM_BLOB', 'LONG_BLOB', 'BLOB'):
        if binary:
            size = internal_size
            return ('LONGBLOB' if size < 0 or size > 16777215 else 'MEDIUMBLOB' if size > 65535 else 'BLOB' if size > 255 else 'TINYBLOB')
        size = display_size
        return 'LONGTEXT' if size > 16777215 else 'MEDIUMTEXT' if size > 65535 else 'TEXT' if size > 255 else 'TINYTEXT'
    if type_name in ('JSON', 'GEOMETRY'):
        return type_name
    return None


def _field(item, index):
    return item[index] if len(item) > index else None


def columns(cursor):
    descriptions = cursor.description or ()
    type_names = _type_names()
    metadata = getattr(cursor, 'metadata', None) or {}
    bases = [str(item[0]) or f'column_{i + 1}'
             for i, item in enumerate(descriptions)]
    reserved, used, result = set(bases), set(), []
    for i, item in enumerate(descriptions):
        name, suffix = bases[i], 2
        while name in used:
            name = f'{bases[i]}#{suffix}'
            suffix += 1
            if name in reserved:
                name = bases[i]
        used.add(name)
        native = {key: values[i] for key, values in metadata.items()}
        # Connector/Python 1.1.14 reverses these two MYSQL_FIELD members in
        # Cursor.metadata. Keep the public metadata names semantically correct.
        if 'length' in native and 'max_length' in native:
            native['length'], native['max_length'] = (
                native['max_length'], native['length'])
        flags = native.get('flags')
        result.append({
            'name': name, 'native_name': str(item[0]), 'ordinal': i,
            'native_type': type_names.get(item[1], str(item[1])), 'native_type_code': item[1],
            'nullable': item[6] if len(item) > 6 else None,
            'unsigned': bool(flags & 32) if flags is not None else None,
            'native_metadata': native,
            'ddl_type': ddl_type(
                type_names.get(item[1]), display_size=_field(item, 2), internal_size=_field(item, 3), precision=_field(item, 4), scale=_field(item, 5),
                decimals=native.get('decimals'), flags=flags, charset=native.get('charset')),
            'cell_type': 'json' if native.get('charset') == 63 and
            item[1] in {15, 16, 249, 250, 251, 252, 253, 254, 255} else 'text',
            'metadata_source': 'mariadb-connector-python.column-definition',
        })
    return result


def parameter(item):
    if isinstance(item, bytearray):
        return bytes(item)
    if item is None or isinstance(item, (str, bool, bytes)):
        return item
    if type(item) is int and abs(item) <= SAFE_INTEGER:
        return item
    if type(item) is float and math.isfinite(item):
        return item
    if isinstance(item, Mapping):
        encoding, data = item.get('encoding'), item.get('data')
        if (set(item) - {'encoding', 'data', 'byte_length'} or
                not isinstance(data, str)):
            raise RelationalClientError('MariaDB typed parameter is invalid')
        if encoding == 'base64':
            try:
                raw = base64.b64decode(data, validate=True)
            except (ValueError, binascii.Error):
                raise RelationalClientError(
                    'MariaDB binary parameter is invalid') from None
            if 'byte_length' in item and (
                    type(item['byte_length']) is not int or
                    item['byte_length'] != len(raw)):
                raise RelationalClientError(
                    'MariaDB binary parameter length does not match')
            return raw
        if set(item) != {'encoding', 'data'}:
            raise RelationalClientError('MariaDB numeric parameter is invalid')
        if encoding == 'integer' and re.fullmatch(r'-?[0-9]{1,65}', data):
            number = int(data)
            # Connector/Python's binary integer encoder silently truncates
            # wider integers. MariaDB DECIMAL binds their exact value instead.
            return (number if -(1 << 63) <= number < (1 << 64)
                    else Decimal(data))
        if encoding == 'decimal' and len(data) <= 1024:
            try:
                number = Decimal(data)
                if number.is_finite():
                    return number
            except InvalidOperation:
                pass
    raise RelationalClientError(
        'MariaDB parameter requires an exact supported value '
        'or typed envelope')


def parameters(items):
    if items is None:
        return ()
    if isinstance(items, Mapping):
        if not all(isinstance(name, str) for name in items):
            raise RelationalClientError('MariaDB parameter names must be text')
        return {name: parameter(item) for name, item in items.items()}
    if isinstance(items, (list, tuple)):
        return tuple(parameter(item) for item in items)
    raise RelationalClientError(
        'MariaDB parameters must be an object or array')


class Cursor:
    def __init__(self, connection):
        self.native = connection.cursor(buffered=False)
        if (not hasattr(self.native, 'cdeadmin_exact_temporals') or
                getattr(self.native, 'cdeadmin_checked_fetch_errors', False) is not True):
            self.native.close()
            raise ExactTemporalConnectorRequired(
                'MariaDB requires the ScratchBird Studio '
                'connector build with exact temporals and native fetch errors')
        self.native.cdeadmin_exact_temporals = True

    def __getattr__(self, name):
        return getattr(self.native, name)

    def fetchone(self):
        row = self.native.fetchone()
        return None if row is None else tuple(value(item) for item in row)
