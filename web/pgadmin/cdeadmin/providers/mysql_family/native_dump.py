"""MySQL and MariaDB logical dump and load over a DB-API connection (UT-06).

Clean-room: written from the public MySQL 9.7 and MariaDB 12.2 manuals and observed server
behaviour (docs/UT-06_MYSQL_MARIADB_NATIVE_DUMP_LOAD.md). No vendor tool and no external process.

The module is driver independent: it takes any DB-API connection whose ``cursor().execute(sql)``
accepts text without parameters, and builds every statement itself with the quoting helpers below.
It holds no module-level mutable state; worker threads exchange data only through return values and
a thread-safe queue.
"""
import codecs
from concurrent.futures import ThreadPoolExecutor
import datetime
import hashlib
import json
from pathlib import Path
import queue
import re
import tempfile

SCHEMA_TEMPLATE = 'cdeadmin.%s-logical-backup.v1'
ENGINES = ('mysql', 'mariadb')
MAX_IDENTIFIER = 64
LOAD_CHUNK = 1 << 20

DEFAULT_OPTIONS = {
    'include_schema': True, 'include_data': True, 'single_transaction': True, 'lock_all_tables': False,
    'add_drop_database': True, 'add_drop_table': True, 'routines': True, 'events': True, 'triggers': True,
    'hex_blob': True, 'order_by_primary': False, 'extended_insert': True, 'complete_insert': False,
    'comments': True, 'dump_date': True, 'tz_utc': True, 'include_tables': None, 'exclude_tables': None,
    'max_statement_bytes': 1 << 20, 'threads': 1,
    'flush_logs': False, 'replication_position': 'NONE', 'gtid': False, 'exact_position': False,
}
_TEXT_CHARSETS = {'utf8mb4': 'utf-8', 'utf8mb3': 'utf-8', 'utf8': 'utf-8', 'ascii': 'ascii'}
_BINARY_TYPES = {'binary', 'varbinary', 'tinyblob', 'blob', 'mediumblob', 'longblob'}
_GEOMETRY_TYPES = {'geometry', 'point', 'linestring', 'polygon', 'multipoint', 'multilinestring',
                   'multipolygon', 'geometrycollection'}
_NUMBER_TYPES = {'tinyint', 'smallint', 'mediumint', 'int', 'integer', 'bigint', 'decimal', 'numeric', 'year',
                 'dec', 'fixed'}
_TEMPORAL_TYPES = {'date', 'time', 'datetime', 'timestamp'}
_NUMBER_TEXT = re.compile(rb'-?[0-9]+(\.[0-9]+)?\Z')
_ESCAPES = {0: '\\0', 10: '\\n', 13: '\\r', 26: '\\Z', 39: "\\'", 92: '\\\\'}


class DumpError(Exception):
    """A dump request or source that cannot be written faithfully."""


class LoadError(Exception):
    """A script, artifact or statement that cannot be loaded."""

    def __init__(self, message, statement_number=None, offset=None, statement_start=''):
        super().__init__(message)
        self.statement_number = statement_number
        self.offset = offset
        self.statement_start = statement_start


# --------------------------------------------------------------------------------------------
# literals and identifiers
# --------------------------------------------------------------------------------------------

def quote_identifier(name):
    if not isinstance(name, str) or not name or len(name) > MAX_IDENTIFIER or '\x00' in name or name != name.rstrip(' '):
        raise DumpError('Name cannot be represented as a MySQL identifier')
    return '`' + name.replace('`', '``') + '`'


def _hex_literal(data, charset=None):
    prefix = '_%s ' % charset if charset else ''
    return "%sX'%s'" % (prefix, data.hex().upper())


def string_literal(data, charset):
    """The literal for a character or binary value, exact in every case."""
    data = bytes(data)
    if charset in (None, 'binary'):
        return _hex_literal(data) if data else "''"
    if not data:
        return "''"
    codec = _TEXT_CHARSETS.get(charset)
    if codec is None:
        codec = 'ascii'  # a single or multi byte set: plain text only while it is ASCII
    try:
        text = data.decode(codec)
    except UnicodeDecodeError:
        return _hex_literal(data, charset)
    if charset == 'utf8mb3' or charset == 'utf8':
        if any(ord(c) > 0xFFFF for c in text):
            return _hex_literal(data, charset)
    for ch in text:
        code = ord(ch)
        if code < 32 and code not in (0, 9, 10, 13, 26):
            return _hex_literal(data, charset)
    out = []
    for ch in text:
        code = ord(ch)
        out.append(_ESCAPES.get(code, ch))
    return "'" + ''.join(out) + "'"


def float_literal(value):
    if value != value or value in (float('inf'), float('-inf')):
        raise DumpError('A floating point value the server cannot store was read')
    text = repr(float(value))
    if value == 0 and str(value).startswith('-'):
        return '-0e0'
    if 'e' not in text and 'E' not in text:
        text += 'e0'
    return text


def _text(value):
    if isinstance(value, (bytes, bytearray)):
        return bytes(value).decode('utf-8')
    return value


def _lit(value):
    """A parameter inside a statement we build ourselves."""
    return string_literal(str(value).encode('utf-8'), 'utf8mb4')


# --------------------------------------------------------------------------------------------
# statement splitter
# --------------------------------------------------------------------------------------------

_WS = '\t\n\x0b\x0c\r '
_DELIMITER_LINE = re.compile(r'delimiter[ \t]+([^\s]+)[^\n]*(\n|\Z)', re.I)
_VERSION_DIGITS = re.compile(r'(\d{5,6})')


def _chunks(source):
    if isinstance(source, str):
        yield source
        return
    for chunk in source:
        yield chunk


def _version_number(version):
    if version is None:
        return None
    return version[0] * 10000 + version[1] * 100 + version[2]


def split_statements(source, *, version=None, engine=None):
    """Yield ``(number, character offset, statement)`` from SQL text or an iterable of text chunks.

    Comments before and after a statement are dropped; ``/*!NNNNN ... */`` and ``/*M!NNNNN ... */`` bodies
    are unwrapped when the server would run them and dropped when not; other comments inside a statement
    (optimizer hints included) are kept verbatim.
    """
    feed = _chunks(source)
    state = {'buf': '', 'base': 0, 'eof': False}
    number = 0
    delimiter = ';'
    no_backslash = False
    server_number = _version_number(version)
    i = 0

    def more():
        if state['eof']:
            return False
        try:
            chunk = next(feed)
        except StopIteration:
            state['eof'] = True
            return False
        state['buf'] += chunk
        return True

    while True:
        # drop consumed text between statements so the buffer stays small
        if i > (1 << 16):
            state['buf'] = state['buf'][i:]
            state['base'] += i
            i = 0
        parts = []
        sig_count = 0
        first_offset = None
        pattern = re.compile(r"%s|['\"`#]|--(?=[ \t\r\n\x0b\x0c]|\Z)|/\*|[ \t\r\n\x0b\x0c]+" % re.escape(delimiter))
        ended = False
        while not ended:
            buf = state['buf']
            if i >= len(buf):
                if more():
                    continue
                break
            if sig_count == 0 and buf[i] not in _WS and buf[i] not in '#-/\'"`' + delimiter[:1]:
                if buf[i:i + 9].lower() == 'delimiter' or len(buf) - i < 9 and 'delimiter'.startswith(buf[i:].lower()):
                    if len(buf) - i < 9 or '\n' not in buf[i:] and not state['eof']:
                        if more():
                            continue
                    m = _DELIMITER_LINE.match(state['buf'], i)
                    if m:
                        delimiter = m.group(1)
                        pattern = re.compile(
                            r"%s|['\"`#]|--(?=[ \t\r\n\x0b\x0c]|\Z)|/\*|[ \t\r\n\x0b\x0c]+" % re.escape(delimiter))
                        i = m.end()
                        continue
            m = pattern.search(buf, i)
            if m is None:
                keep = len(delimiter) - 1
                end = len(buf) - keep
                if end > i:
                    if first_offset is None:
                        first_offset = state['base'] + i
                    parts.append(buf[i:end])
                    sig_count = len(parts)
                    i = end
                if more():
                    continue
                if i < len(state['buf']):
                    if first_offset is None:
                        first_offset = state['base'] + i
                    parts.append(state['buf'][i:])
                    sig_count = len(parts)
                    i = len(state['buf'])
                break
            if m.start() > i:
                if first_offset is None:
                    first_offset = state['base'] + i
                parts.append(buf[i:m.start()])
                sig_count = len(parts)
                i = m.start()
            token = m.group(0)
            if token == delimiter:
                i = m.end()
                ended = True
            elif token[0] in _WS:
                if m.end() == len(buf) and more():
                    continue
                if sig_count:
                    parts.append(token)
                i = m.end()
            elif token in ("'", '"', '`'):
                quote = token
                if quote == '`':
                    closing = re.compile(r'(?:[^`]+|``)*`')
                elif no_backslash:
                    closing = re.compile(r'(?:[^%s]+|%s%s)*%s' % (quote, quote, quote, quote), re.S)
                else:
                    closing = re.compile(r'(?:[^%s\\]+|\\.|%s%s)*%s' % (quote, quote, quote, quote), re.S)
                c = closing.match(buf, i + 1)
                if c is None or c.end() == len(buf) and not state['eof']:
                    if more():
                        continue
                    if c is None:
                        raise LoadError('Unterminated quoted text', number + 1, state['base'] + i)
                if first_offset is None:
                    first_offset = state['base'] + i
                parts.append(buf[i:c.end()])
                sig_count = len(parts)
                i = c.end()
            elif token in ('#', '--'):
                newline = buf.find('\n', i)
                if newline < 0:
                    if more():
                        continue
                    newline = len(buf)
                if sig_count:
                    parts.append(buf[i:newline])
                i = newline
            else:  # '/*'
                close = buf.find('*/', i + 2)
                if close < 0:
                    if more():
                        continue
                    raise LoadError('Unterminated comment', number + 1, state['base'] + i)
                body = buf[i + 2:close]
                if body[:1] == '!' or body[:2] == 'M!':
                    mariadb_only = body[:2] == 'M!'
                    rest = body[2:] if mariadb_only else body[1:]
                    digits = _VERSION_DIGITS.match(rest)
                    run_it = True
                    if digits:
                        rest = rest[digits.end():]
                        if server_number is not None and int(digits.group(1)) > server_number:
                            run_it = False
                    if mariadb_only and engine == 'mysql':
                        run_it = False
                    if run_it:
                        if first_offset is None:
                            first_offset = state['base'] + i
                        parts.append(rest)
                        sig_count = len(parts)
                    elif sig_count:
                        pass
                else:
                    if sig_count:
                        parts.append(buf[i:close + 2])
                i = close + 2
        if sig_count:
            text = ''.join(parts[:sig_count]).strip(_WS)
            if text:
                number += 1
                yield number, first_offset, text
                head = text[:200].upper()
                if head.startswith('SET') and 'SQL_MODE' in text.upper():
                    no_backslash = 'NO_BACKSLASH_ESCAPES' in text.upper()
        if not ended:
            return


# --------------------------------------------------------------------------------------------
# helpers shared by dump and load
# --------------------------------------------------------------------------------------------

def _query(connection, sql):
    cursor = connection.cursor()
    try:
        cursor.execute(sql)
        return cursor.fetchall() if cursor.description else []
    finally:
        cursor.close()


def _execute(connection, sql):
    _query(connection, sql)


def _server_version(connection):
    text = _text(_query(connection, 'SELECT VERSION()')[0][0])
    m = re.match(r'(\d+)\.(\d+)\.(\d+)', text)
    if not m:
        raise LoadError('The server version could not be read')
    return text, (int(m.group(1)), int(m.group(2)), int(m.group(3)))


def inventory(connection, database):
    text, _version = _server_version(connection)
    rows = _query(connection, 'SELECT TABLE_NAME, TABLE_TYPE FROM information_schema.TABLES WHERE TABLE_SCHEMA = %s '
                              'ORDER BY TABLE_NAME' % _lit(database))
    return {'runtime_version': text,
            'objects': [{'name': _text(n), 'type': _text(t)} for n, t in rows]}


def metadata_path(path):
    path = Path(path)
    return path.with_name(path.name + '.cdeadmin.json')


def _validate_options(options):
    if not isinstance(options, dict):
        raise DumpError('Dump options must be an object')
    unknown = sorted(set(options) - set(DEFAULT_OPTIONS))
    if unknown:
        raise DumpError('unknown option: ' + ', '.join(unknown))
    merged = dict(DEFAULT_OPTIONS)
    merged.update(options)
    for key in ('include_tables', 'exclude_tables'):
        if merged[key] is not None and (not isinstance(merged[key], (list, tuple)) or
                                        not all(isinstance(x, str) for x in merged[key])):
            raise DumpError('%s must be a list of names' % key)
    # The form's grid sends an empty list when nothing is entered, and says "leave empty for all tables".
    if merged['include_tables'] is not None and len(merged['include_tables']) == 0:
        merged['include_tables'] = None
    if not isinstance(merged['max_statement_bytes'], int) or merged['max_statement_bytes'] < 1024:
        raise DumpError('max_statement_bytes must be at least 1024')
    if not isinstance(merged['threads'], int) or not 1 <= merged['threads'] <= 64:
        raise DumpError('threads must be between 1 and 64')
    if merged['replication_position'] not in ('NONE', 'COMMENTED', 'EXECUTABLE'):
        raise DumpError('replication_position must be NONE, COMMENTED or EXECUTABLE')
    return merged


def _binlog_position(connection, engine):
    statements = (('SHOW BINARY LOG STATUS', 'SHOW MASTER STATUS') if engine == 'mysql'
                  else ('SHOW BINLOG STATUS', 'SHOW MASTER STATUS'))
    for sql in statements:
        try:
            rows = _query(connection, sql)
        except Exception:  # missing privilege or syntax of another version: try the next form
            continue
        if not rows:
            return None
        row = rows[0]
        position = {'file': _text(row[0]), 'position': int(row[1]), 'gtid': None}
        if engine == 'mysql' and len(row) > 4:
            position['gtid'] = _text(row[4]) or None
        elif engine == 'mariadb':
            try:
                position['gtid'] = _text(_query(connection, 'SELECT @@gtid_binlog_pos')[0][0]) or None
            except Exception:
                pass
        return position
    return None


class _Column:
    def __init__(self, row):
        name, data_type, charset, extra, generation = row
        self.name = _text(name)
        self.data_type = _text(data_type).lower()
        self.charset = _text(charset) if charset else ('utf8mb4' if self.data_type == 'json' else None)
        extra = (_text(extra) or '').upper()
        self.generated = bool(_text(generation))
        self.invisible = 'INVISIBLE' in extra

    def select_expression(self):
        quoted = quote_identifier(self.name)
        if self.data_type in ('float', 'double', 'real'):
            return quoted
        if self.data_type == 'bit':
            return 'CAST(%s AS UNSIGNED)' % quoted
        return 'CAST(%s AS BINARY)' % quoted

    def literal(self, value, hex_blob):
        if value is None:
            return 'NULL'
        kind = self.data_type
        if kind in ('float', 'double', 'real'):
            return float_literal(value)
        if kind == 'bit':
            return "b'%s'" % bin(int(value))[2:]
        data = bytes(value)
        if kind in _NUMBER_TYPES:
            if not _NUMBER_TEXT.match(data):
                raise DumpError('A number the dumper cannot write exactly was read from ' + self.name)
            return data.decode('ascii')
        if kind in _TEMPORAL_TYPES:
            return string_literal(data, 'ascii')
        if kind in _GEOMETRY_TYPES:
            return _hex_literal(data)
        if kind in _BINARY_TYPES or self.charset is None:
            if hex_blob or not data:
                return _hex_literal(data) if data else "''"
            literal = string_literal(data, 'utf8mb4')
            return "''" if literal == "''" else ('_binary ' + literal if literal.startswith("'") else _hex_literal(data))
        return string_literal(data, self.charset)


def _table_columns(connection, database, table):
    rows = _query(connection,
                  'SELECT COLUMN_NAME, DATA_TYPE, CHARACTER_SET_NAME, EXTRA, GENERATION_EXPRESSION '
                  'FROM information_schema.COLUMNS WHERE TABLE_SCHEMA = %s AND TABLE_NAME = %s '
                  'ORDER BY ORDINAL_POSITION' % (_lit(database), _lit(table)))
    return [_Column(r) for r in rows]


# --------------------------------------------------------------------------------------------
# dump
# --------------------------------------------------------------------------------------------

def _header(engine, opts, database, version_text, started):
    lines = []
    if opts['comments']:
        lines += ['-- ScratchBird Studio native logical dump (%s %s)' % (engine, version_text),
                  '-- Database: ' + database.replace('\n', ' '), '']
    lines += [
        '/*!40101 SET @OLD_CHARACTER_SET_CLIENT=@@CHARACTER_SET_CLIENT */;',
        '/*!40101 SET @OLD_COLLATION_CONNECTION=@@COLLATION_CONNECTION */;',
        '/*!40101 SET NAMES utf8mb4 */;',
        '/*!40103 SET @OLD_TIME_ZONE=@@TIME_ZONE */;',
    ]
    if opts['tz_utc']:
        lines.append("/*!40103 SET TIME_ZONE='+00:00' */;")
    lines += [
        '/*!40014 SET @OLD_UNIQUE_CHECKS=@@UNIQUE_CHECKS, UNIQUE_CHECKS=0 */;',
        '/*!40014 SET @OLD_FOREIGN_KEY_CHECKS=@@FOREIGN_KEY_CHECKS, FOREIGN_KEY_CHECKS=0 */;',
        "/*!40101 SET @OLD_SQL_MODE=@@SQL_MODE, SQL_MODE='NO_AUTO_VALUE_ON_ZERO' */;"]
    if engine == 'mysql':  # MariaDB 12.2 deprecates sql_notes
        lines.append('/*!40111 SET @OLD_SQL_NOTES=@@SQL_NOTES, SQL_NOTES=0 */;')
    lines.append('')
    return '\n'.join(lines) + '\n'


def _footer(engine, opts, started):
    lines = ['', '/*!40101 SET SQL_MODE=@OLD_SQL_MODE */;',
             '/*!40014 SET FOREIGN_KEY_CHECKS=@OLD_FOREIGN_KEY_CHECKS */;',
             '/*!40014 SET UNIQUE_CHECKS=@OLD_UNIQUE_CHECKS */;',
             '/*!40103 SET TIME_ZONE=@OLD_TIME_ZONE */;',
             '/*!40101 SET CHARACTER_SET_CLIENT=@OLD_CHARACTER_SET_CLIENT */;',
             '/*!40101 SET COLLATION_CONNECTION=@OLD_COLLATION_CONNECTION */;']
    if engine == 'mysql':
        lines.append('/*!40111 SET SQL_NOTES=@OLD_SQL_NOTES */;')
    if opts['comments']:
        stamp = ' on ' + started if opts['dump_date'] else ''
        lines.append('-- Dump completed' + stamp)
    return '\n'.join(lines) + '\n'


def _position_statements(engine, opts, position):
    if position is None:
        raise DumpError('The binary log position is not available to this account or the log is off')
    comment = '-- ' if opts['replication_position'] == 'COMMENTED' else ''
    if engine == 'mysql':
        lines = ["CHANGE REPLICATION SOURCE TO SOURCE_LOG_FILE=%s, SOURCE_LOG_POS=%d;" % (_lit(position['file']),
                                                                                       position['position'])]
    elif opts['gtid']:
        if not position.get('gtid'):
            raise DumpError('The GTID position is not available')
        lines = ['CHANGE MASTER TO MASTER_USE_GTID=slave_pos;', 'SET GLOBAL gtid_slave_pos=%s;' % _lit(position['gtid'])]
    else:
        lines = ['CHANGE MASTER TO MASTER_LOG_FILE=%s, MASTER_LOG_POS=%d;' % (_lit(position['file']),
                                                                              position['position'])]
    return ''.join(comment + line + '\n' for line in lines) + '\n'


def _write_table_data(connection, database, table, opts, write):
    """Stream one table's rows as INSERT statements through ``write`` (or only count them when ``write`` is None).

    Returns ``(rows, checksum)``: the checksum is the sum modulo 2**256 of the SHA-256 of each row's literal text,
    so it does not depend on row order or on how rows are grouped into statements.
    """
    columns = [c for c in _table_columns(connection, database, table) if not c.generated]
    if not columns:
        return 0, '0' * 64
    full = _table_columns(connection, database, table)
    explicit = opts['complete_insert'] or len(columns) != len(full) or any(c.invisible for c in columns)
    names = ', '.join(quote_identifier(c.name) for c in columns)
    prefix = 'INSERT INTO %s %sVALUES ' % (quote_identifier(table), '(%s) ' % names if explicit else '')
    select = 'SELECT %s FROM %s.%s' % (', '.join(c.select_expression() for c in columns),
                                       quote_identifier(database), quote_identifier(table))
    if opts['order_by_primary']:
        keys = _query(connection, 'SELECT COLUMN_NAME FROM information_schema.KEY_COLUMN_USAGE WHERE '
                                  "TABLE_SCHEMA = %s AND TABLE_NAME = %s AND CONSTRAINT_NAME = 'PRIMARY' "
                                  'ORDER BY ORDINAL_POSITION' % (_lit(database), _lit(table)))
        if keys:
            select += ' ORDER BY ' + ', '.join(quote_identifier(_text(k[0])) for k in keys)
    limit = opts['max_statement_bytes']
    extended = opts['extended_insert']
    pending = []
    size = 0
    rows = 0
    total = 0
    cursor = connection.cursor()
    try:
        cursor.execute(select)
        while True:
            batch = cursor.fetchmany(1000)
            if not batch:
                break
            for row in batch:
                text = '(' + ','.join(c.literal(v, opts['hex_blob']) for c, v in zip(columns, row)) + ')'
                rows += 1
                total = (total + int.from_bytes(hashlib.sha256(text.encode('utf-8')).digest(), 'big')) % (1 << 256)
                if write is None:
                    continue
                if not extended:
                    write(prefix + text + ';\n')
                    continue
                if pending and size + len(text) + 1 > limit:
                    write(prefix + ','.join(pending) + ';\n')
                    pending, size = [], 0
                pending.append(text)
                size += len(text) + 1
        if pending:
            write(prefix + ','.join(pending) + ';\n')
    finally:
        cursor.close()
    return rows, '%064x' % total


def _spool_table(connection, database, table, opts):
    spool = tempfile.SpooledTemporaryFile(max_size=8 << 20, mode='w+b')
    counted = {'bytes': 0}

    def write(text):
        data = text.encode('utf-8')
        counted['bytes'] += len(data)
        spool.write(data)
    rows, checksum = _write_table_data(connection, database, table, opts, write)
    spool.seek(0)
    return spool, rows, checksum


def _dependency_order(views):
    """views: {name: definition text}; a view comes after the views it names."""
    remaining = dict(views)
    ordered = []
    while remaining:
        ready = [n for n, text in sorted(remaining.items())
                 if not any(('`%s`' % other) in text for other in remaining if other != n)]
        if not ready:  # a cycle or a name that merely appears in text: keep the name order
            ready = [sorted(remaining)[0]]
        for name in ready:
            ordered.append(name)
            del remaining[name]
    return ordered


def _routine_block(kind, name, row):
    sql_mode = _text(row[1]) or ''
    create = _text(row[2])
    if not create:
        raise DumpError('The definition of %s %s is not visible to this account' % (kind.lower(), name))
    charset, collation = _text(row[3]), _text(row[4])
    return ('/*!50003 SET @saved_cs_client = @@character_set_client */;\n'
            '/*!50003 SET @saved_cs_results = @@character_set_results */;\n'
            '/*!50003 SET @saved_col_connection = @@collation_connection */;\n'
            '/*!50003 SET character_set_client = %s */;\n/*!50003 SET collation_connection = %s */;\n'
            "/*!50003 SET @saved_sql_mode = @@sql_mode */;\n/*!50003 SET sql_mode = %s */;\n"
            'DELIMITER ;;\n%s ;;\nDELIMITER ;\n'
            '/*!50003 SET sql_mode = @saved_sql_mode */;\n'
            '/*!50003 SET character_set_client = @saved_cs_client */;\n'
            '/*!50003 SET collation_connection = @saved_col_connection */;\n') % (
        charset, collation, _lit(sql_mode), create)


def dump_database(connection, database, sink, *, engine, options=None, connection_factory=None,
                  _after_snapshot=None):
    """Write the logical dump of one database to ``sink`` (a binary file object); return a report."""
    if engine not in ENGINES:
        raise DumpError('engine must be mysql or mariadb')
    qdb = quote_identifier(database)
    opts = _validate_options(options or {})
    if opts['gtid'] and engine != 'mariadb':
        raise DumpError('the gtid option applies to MariaDB only')
    version_text, _version = _server_version(connection)
    started = datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')
    report = {'engine': engine, 'database': database, 'server_version': version_text, 'tables': 0, 'views': 0,
              'rows': 0, 'bytes': 0, 'consistent': False, 'binlog': None, 'threads_used': 1,
              'fallback_reason': None, 'table_checksums': {}, 'position_exact': False, 'server_uuid': None}
    count = {'bytes': 0}

    def write(text):
        data = text.encode('utf-8')
        count['bytes'] += len(data)
        sink.write(data)

    if not _query(connection, 'SELECT 1 FROM information_schema.SCHEMATA WHERE SCHEMA_NAME = %s' % _lit(database)):
        raise DumpError('The database does not exist or is not visible')
    kinds = _query(connection, 'SELECT TABLE_NAME, TABLE_TYPE FROM information_schema.TABLES WHERE TABLE_SCHEMA = %s '
                               'ORDER BY TABLE_NAME' % _lit(database))
    tables, views, sequences = [], [], []
    for name, kind in kinds:
        name, kind = _text(name), _text(kind)
        {'VIEW': views, 'SEQUENCE': sequences}.get(kind, tables).append(name)
    for key in ('include_tables', 'exclude_tables'):
        for wanted in opts[key] or ():
            if wanted not in tables + views + sequences:
                raise DumpError('%s names an object that does not exist: %s' % (key, wanted))
    def selected(name):
        if opts['include_tables'] is not None and name not in opts['include_tables']:
            return False
        return name not in (opts['exclude_tables'] or ())
    tables = [t for t in tables if selected(t)]
    views = [v for v in views if selected(v)]
    sequences = [s for s in sequences if selected(s)]

    _execute(connection, 'SET NAMES utf8mb4')
    if opts['tz_utc']:
        _execute(connection, "SET SESSION time_zone = '+00:00'")
    workers = []
    locked = False
    transaction = False
    try:
        wanted_threads = min(opts['threads'], len(tables)) if opts['include_data'] else 1
        if wanted_threads > 1 and (connection_factory is None or not opts['single_transaction']):
            report['fallback_reason'] = 'a connection factory and single_transaction are needed for threads'
            wanted_threads = 1
        wants_lock = wanted_threads > 1 or ((opts['exact_position'] or opts['replication_position'] != 'NONE')
                                            and opts['single_transaction'])
        if wants_lock:
            try:
                _execute(connection, 'FLUSH TABLES WITH READ LOCK')
                locked = True
                report['position_exact'] = True
            except Exception as error:
                if wanted_threads > 1:
                    report['fallback_reason'] = 'global read lock not available: %s' % str(error)[:160]
                    wanted_threads = 1
        if opts['flush_logs']:
            _execute(connection, 'FLUSH LOGS')
        if opts['single_transaction']:
            _execute(connection, 'SET SESSION TRANSACTION ISOLATION LEVEL REPEATABLE READ')
            _execute(connection, 'START TRANSACTION WITH CONSISTENT SNAPSHOT')
            transaction = True
            report['consistent'] = True
        elif opts['lock_all_tables'] and tables:
            _execute(connection, 'LOCK TABLES ' + ', '.join('%s.%s READ' % (qdb, quote_identifier(t)) for t in tables))
            locked = True
            report['consistent'] = True
        if wanted_threads > 1:
            for _ in range(wanted_threads):
                extra = connection_factory()
                workers.append(extra)
                _execute(extra, 'SET NAMES utf8mb4')
                if opts['tz_utc']:
                    _execute(extra, "SET SESSION time_zone = '+00:00'")
                _execute(extra, 'SET SESSION TRANSACTION ISOLATION LEVEL REPEATABLE READ')
                _execute(extra, 'START TRANSACTION WITH CONSISTENT SNAPSHOT')
            report['threads_used'] = len(workers)
        report['binlog'] = _binlog_position(connection, engine)
        if engine == 'mysql':
            try:
                report['server_uuid'] = _text(_query(connection, 'SELECT @@server_uuid')[0][0])
            except Exception:
                pass
        if locked and opts['lock_all_tables'] is False:
            _execute(connection, 'UNLOCK TABLES')
            locked = False
        if _after_snapshot is not None:
            _after_snapshot()

        write(_header(engine, opts, database, version_text, started))
        if opts['replication_position'] != 'NONE':
            write(_position_statements(engine, opts, report['binlog']))
        if opts['include_schema']:
            if opts['add_drop_database']:
                write('/*!40000 DROP DATABASE IF EXISTS %s*/;\n' % qdb)
            create = _text(_query(connection, 'SHOW CREATE DATABASE ' + qdb)[0][1])
            write(re.sub(r'^CREATE DATABASE ', 'CREATE DATABASE /*!32312 IF NOT EXISTS*/ ', create, count=1) + ';\n')
        write('USE %s;\n\n' % qdb)

        if opts['include_schema']:
            for sequence in sequences:
                qs = quote_identifier(sequence)
                if opts['add_drop_table']:
                    write('DROP SEQUENCE IF EXISTS %s;\n' % qs)
                write(_text(_query(connection, 'SHOW CREATE SEQUENCE %s.%s' % (qdb, qs))[0][1]) + ';\n')
                if opts['include_data']:
                    value = _query(connection, 'SELECT NEXT_NOT_CACHED_VALUE FROM %s.%s' % (qdb, qs))[0][0]
                    write('SELECT SETVAL(%s, %s, 0);\n' % (qs, _text(value)))
                write('\n')

        pool = None
        futures = {}
        slots = None
        if workers and opts['include_data']:
            slots = queue.Queue()
            for w in workers:
                slots.put(w)

            def job(table):
                worker = slots.get()
                try:
                    return _spool_table(worker, database, table, opts)
                finally:
                    slots.put(worker)
            pool = ThreadPoolExecutor(max_workers=len(workers))
            futures = {t: pool.submit(job, t) for t in tables}
        try:
            for table in tables:
                qt = quote_identifier(table)
                if opts['include_schema']:
                    if opts['comments']:
                        write('--\n-- Table structure for table %s\n--\n\n' % qt.replace('\n', ' '))
                    if opts['add_drop_table']:
                        write('DROP TABLE IF EXISTS %s;\n' % qt)
                    write(_text(_query(connection, 'SHOW CREATE TABLE %s.%s' % (qdb, qt))[0][1]) + ';\n\n')
                if opts['include_data']:
                    if futures:
                        spool, rows, checksum = futures[table].result()
                        with spool:
                            while True:
                                block = spool.read(1 << 20)
                                if not block:
                                    break
                                count['bytes'] += len(block)
                                sink.write(block)
                    else:
                        rows, checksum = _write_table_data(connection, database, table, opts, write)
                    write('\n')
                    report['rows'] += rows
                    report['table_checksums'][table] = {'rows': rows, 'checksum': checksum}
                report['tables'] += 1
        finally:
            if pool is not None:
                pool.shutdown(wait=True, cancel_futures=True)

        if opts['include_schema']:
            if opts['routines']:
                routines = _query(connection, 'SELECT ROUTINE_TYPE, ROUTINE_NAME FROM information_schema.ROUTINES '
                                              'WHERE ROUTINE_SCHEMA = %s ORDER BY ROUTINE_TYPE DESC, ROUTINE_NAME'
                                  % _lit(database))
                for kind, name in routines:
                    kind, name = _text(kind), _text(name)
                    if kind not in ('PROCEDURE', 'FUNCTION'):
                        continue
                    row = _query(connection, 'SHOW CREATE %s %s.%s' % (kind, qdb, quote_identifier(name)))[0]
                    if opts['add_drop_table']:
                        write('/*!50003 DROP %s IF EXISTS %s*/;\n' % (kind, quote_identifier(name)))
                    write(_routine_block(kind, name, row) + '\n')
            definitions = {}
            for view in views:
                row = _query(connection, 'SHOW CREATE VIEW %s.%s' % (qdb, quote_identifier(view)))[0]
                definitions[view] = row
            for view in _dependency_order({v: _text(r[1]) for v, r in definitions.items()}):
                row = definitions[view]
                if opts['add_drop_table']:
                    write('DROP VIEW IF EXISTS %s;\n' % quote_identifier(view))
                write('/*!50001 SET @saved_cs_client = @@character_set_client */;\n'
                      '/*!50001 SET @saved_col_connection = @@collation_connection */;\n'
                      '/*!50001 SET character_set_client = %s */;\n/*!50001 SET collation_connection = %s */;\n'
                      '%s;\n'
                      '/*!50001 SET character_set_client = @saved_cs_client */;\n'
                      '/*!50001 SET collation_connection = @saved_col_connection */;\n\n' % (
                          _text(row[2]), _text(row[3]), _text(row[1])))
                report['views'] += 1
            if opts['triggers']:
                triggers = _query(connection, 'SELECT TRIGGER_NAME, EVENT_OBJECT_TABLE FROM '
                                              'information_schema.TRIGGERS WHERE TRIGGER_SCHEMA = %s '
                                              'ORDER BY TRIGGER_NAME' % _lit(database))
                for name, table in triggers:
                    name, table = _text(name), _text(table)
                    if table not in tables:
                        continue
                    row = _query(connection, 'SHOW CREATE TRIGGER %s.%s' % (qdb, quote_identifier(name)))[0]
                    if opts['add_drop_table']:
                        write('/*!50032 DROP TRIGGER IF EXISTS %s */;\n' % quote_identifier(name))
                    write(_routine_block('TRIGGER', name, row) + '\n')
            if opts['events']:
                events = _query(connection, 'SELECT EVENT_NAME FROM information_schema.EVENTS WHERE EVENT_SCHEMA = %s '
                                            'ORDER BY EVENT_NAME' % _lit(database))
                for (name,) in events:
                    name = _text(name)
                    row = _query(connection, 'SHOW CREATE EVENT %s.%s' % (qdb, quote_identifier(name)))[0]
                    create = _text(row[3])
                    if not create:
                        raise DumpError('The definition of event %s is not visible to this account' % name)
                    if opts['add_drop_table']:
                        write('/*!50106 DROP EVENT IF EXISTS %s */;\n' % quote_identifier(name))
                    write('/*!50106 SET @save_time_zone = @@TIME_ZONE */;\n/*!50106 SET TIME_ZONE = %s */;\n'
                          '/*!50003 SET @saved_sql_mode = @@sql_mode */;\n/*!50003 SET sql_mode = %s */;\n'
                          'DELIMITER ;;\n%s ;;\nDELIMITER ;\n/*!50003 SET sql_mode = @saved_sql_mode */;\n'
                          '/*!50106 SET TIME_ZONE = @save_time_zone */;\n\n' % (
                              _lit(_text(row[2])), _lit(_text(row[1]) or ''), create))
        write(_footer(engine, opts, started))
    finally:
        for extra in workers:
            try:
                _execute(extra, 'ROLLBACK')
            finally:
                extra.close()
        if locked:
            _execute(connection, 'UNLOCK TABLES')
        if transaction:
            _execute(connection, 'COMMIT')
    report['bytes'] = count['bytes']
    return report


# --------------------------------------------------------------------------------------------
# load
# --------------------------------------------------------------------------------------------

def _read_chunks(source):
    if isinstance(source, (str, Path)) and not (isinstance(source, str) and ('\n' in source or ';' in source)):
        path = Path(source)
        with path.open('rb') as handle:
            yield from _read_chunks(handle)
        return
    if isinstance(source, str):
        yield source
        return
    decoder = codecs.getincrementaldecoder('utf-8')('strict')
    while True:
        block = source.read(LOAD_CHUNK)
        if not block:
            break
        try:
            yield decoder.decode(block) if isinstance(block, bytes) else block
        except UnicodeDecodeError:
            raise LoadError('The script is not valid UTF-8') from None
    try:
        tail = decoder.decode(b'', final=True)
    except UnicodeDecodeError:
        raise LoadError('The script is not valid UTF-8') from None
    if tail:
        yield tail


def _execute_counting(connection, sql):
    cursor = connection.cursor()
    try:
        cursor.execute(sql)
        if cursor.description:
            cursor.fetchall()
        count = getattr(cursor, 'warning_count', None)
        if not isinstance(count, int):
            count = getattr(cursor, 'warnings', 0)
        return count if isinstance(count, int) else 0
    finally:
        cursor.close()


def load_script(connection, source, *, engine, stop_on_error=True, dry_run=False, show_warnings=False):
    """Run a SQL script on ``connection``; stop at the first error unless told to continue."""
    if engine not in ENGINES:
        raise LoadError('engine must be mysql or mariadb')
    version_text, version = _server_version(connection)
    report = {'statements': 0, 'errors': 0, 'error_messages': [], 'warnings': [], 'server_version': version_text}
    for number, offset, statement in split_statements(_read_chunks(source), version=version, engine=engine):
        if dry_run:
            report['statements'] += 1
            continue
        try:
            warned = _execute_counting(connection, statement)
            report['statements'] += 1
            if show_warnings and warned and len(report['warnings']) < 50:
                for level, code, message in _query(connection, 'SHOW WARNINGS'):
                    report['warnings'].append({'statement': number, 'level': _text(level), 'code': int(code),
                                               'message': _text(message)[:300]})
        except Exception as error:
            if stop_on_error:
                raise LoadError('Statement %d failed: %s' % (number, str(error)[:300]), number, offset,
                                statement[:200]) from error
            report['errors'] += 1
            if len(report['error_messages']) < 20:
                report['error_messages'].append({'statement': number, 'message': str(error)[:300]})
    return report


# --------------------------------------------------------------------------------------------
# artifacts (script plus ScratchBird Studio metadata)
# --------------------------------------------------------------------------------------------

def _file_digest(path):
    digest = hashlib.sha256()
    size = 0
    with Path(path).open('rb') as handle:
        while True:
            block = handle.read(1 << 20)
            if not block:
                break
            digest.update(block)
            size += len(block)
    return digest.hexdigest(), size


def write_artifact(connection, path, database, *, engine, options=None, connection_factory=None):
    path = Path(path)
    meta = metadata_path(path)
    if path.exists() or meta.exists():
        raise DumpError('The backup artifact already exists')
    before = inventory(connection, database)
    try:
        with path.open('xb') as sink:
            report = dump_database(connection, database, sink, engine=engine, options=options or {},
                                   connection_factory=connection_factory)
        digest, size = _file_digest(path)
        if size == 0:
            raise DumpError('The dump produced an empty file')
        metadata = {
            'schema': SCHEMA_TEMPLATE % engine, 'engine_id': engine,
            'reference_version': before['runtime_version'], 'database': database,
            'dump_file': path.name, 'dump_sha256': digest, 'dump_size': size,
            'source_inventory': before,
            'backup_options': {k: v for k, v in (options or {}).items()},
            'dump_report': {k: report[k] for k in ('tables', 'views', 'rows', 'consistent', 'binlog', 'threads_used',
                                                   'position_exact')},
            'source': {'version': before['runtime_version'], 'server_uuid': report['server_uuid']},
            'completed_at': datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'),
            'table_checksums': report['table_checksums'],
        }
        with meta.open('x', encoding='utf-8') as stream:
            json.dump(metadata, stream, indent=2, sort_keys=True)
            stream.write('\n')
        return metadata
    except BaseException:
        path.unlink(missing_ok=True)
        meta.unlink(missing_ok=True)
        raise


class CountingSink:
    """A sink that keeps nothing and counts bytes: a dry run of a dump."""

    def __init__(self):
        self.bytes = 0

    def write(self, data):
        self.bytes += len(data)
        return len(data)


def _read_metadata(path, database, engine):
    """Validate an artifact against its metadata; returns ``(metadata, sha256, size)``."""
    path = Path(path)
    meta = metadata_path(path)
    if not path.is_file() or not meta.is_file():
        raise LoadError('The restore source lacks its ScratchBird Studio metadata')
    try:
        metadata = json.loads(meta.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        raise LoadError('The restore metadata is invalid') from None
    if metadata.get('engine_id') != engine or metadata.get('schema') != SCHEMA_TEMPLATE % engine:
        raise LoadError('The restore metadata is for another engine')
    if metadata.get('database') != database:
        raise LoadError('The restore metadata is for another database')
    if metadata.get('dump_file') != path.name:
        raise LoadError('The restore metadata does not match the dump file')
    digest, size = _file_digest(path)
    if digest != metadata.get('dump_sha256') or size != metadata.get('dump_size'):
        raise LoadError('The restore dump checksum does not match its metadata')
    return metadata, digest, size


def _compare_tables(connection, database, metadata):
    """Recompute each table's row count and checksum from the live database and compare with the artifact."""
    stored = metadata.get('backup_options') or {}
    opts = _validate_options({k: v for k, v in stored.items() if k in DEFAULT_OPTIONS})
    _execute(connection, 'SET NAMES utf8mb4')
    if opts['tz_utc']:
        _execute(connection, "SET SESSION time_zone = '+00:00'")
    result = {}
    for table, expected in sorted((metadata.get('table_checksums') or {}).items()):
        try:
            rows, checksum = _write_table_data(connection, database, table, opts, None)
        except Exception as error:
            result[table] = {'match': False, 'reason': 'unreadable: %s' % str(error)[:160],
                             'rows_expected': expected['rows']}
            continue
        result[table] = {'match': rows == expected['rows'] and checksum == expected['checksum'],
                         'rows_expected': expected['rows'], 'rows_live': rows}
    return result


def verify_artifact(connection, path, database, *, engine, compare_live=True):
    """Check an artifact's integrity and, optionally, that the live database still holds its data."""
    path = Path(path)
    metadata, digest, size = _read_metadata(path, database, engine)
    result = {'artifact_sha256': digest, 'artifact_total_bytes': size, 'integrity_verified': True,
              'statements': 0, 'compared_live': bool(compare_live), 'data_verified': False}
    version = None
    if connection is not None:
        _text_version, version = _server_version(connection)
    try:
        for _number, _offset, _statement in split_statements(_read_chunks(path), version=version, engine=engine):
            result['statements'] += 1
    except LoadError as error:
        raise LoadError('The script cannot be parsed: %s' % error) from None
    if not compare_live:
        return result
    after = inventory(connection, database)
    expected = (metadata.get('source_inventory') or {}).get('objects')
    result['inventory_matches'] = isinstance(expected, list) and after['objects'] == expected
    result['tables'] = _compare_tables(connection, database, metadata)
    result['data_verified'] = result['inventory_matches'] and all(t['match'] for t in result['tables'].values())
    return result


def restore_artifact(connection, path, database, *, engine, options=None):
    path = Path(path)
    options = options or {}
    metadata, digest, size = _read_metadata(path, database, engine)
    if options.get('dry_run'):
        report = load_script(connection, path, engine=engine, dry_run=True)
        return {'dry_run': True, 'statements': report['statements'], 'artifact_sha256': digest,
                'artifact_total_bytes': size, 'metadata_validated': True}
    report = load_script(connection, path, engine=engine, stop_on_error=options.get('abort_on_error', True),
                         show_warnings=bool(options.get('show_warnings', False)))
    after = inventory(connection, database)
    expected = metadata.get('source_inventory', {}).get('objects')
    if not isinstance(expected, list) or after['objects'] != expected:
        raise LoadError('The restored objects do not match the source inventory')
    result = {'dry_run': False, 'statements': report['statements'], 'artifact_sha256': digest,
              'artifact_total_bytes': size, 'object_postcondition_passed': True,
              'observed_objects': after['objects'], 'errors': report['errors'], 'warnings': report['warnings'],
              'runtime_version': after['runtime_version']}
    if options.get('checksum'):
        tables = _compare_tables(connection, database, metadata)
        result['data_verification'] = tables
        if not all(t['match'] for t in tables.values()):
            raise LoadError('The restored table data does not match the artifact checksums')
        result['data_verified'] = True
    return result
