# A small PostgreSQL frontend/backend protocol 3.0 client for the native utilities that talk to a server.
#
# Standard library only. It supports what the ported utilities use and what the host-tool pipeline allows: TCP or
# Unix-socket connections, the simple query protocol, the extended protocol (parse, bind, execute; text parameters
# and results), COPY FROM STDIN, text results, and trust authentication. A server that asks for a
# password is refused the way libpq refuses a connection made without one ("fe_sendauth: no password supplied"), because
# the host-tool pipeline has no channel for a password.
#
# Error messages are built the way libpq's PQerrorMessage() builds them so a utility's output matches the C program's.
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team; PostgreSQL Licence.

import os
import socket
import struct

PROTOCOL_3_0 = 196608


class WireError(Exception):
    """A connection could not be made; the text is what libpq would report."""


class Result(object):
    """PGresult: ``status`` is tuples, command or error."""

    def __init__(self):
        self.status = 'command'
        self.rows = []
        self.fields = {}
        self.columns = []
        self.tag = ''

    def error_field(self, code):
        return self.fields.get(code)

    @property
    def severity(self):
        return self.fields.get('V') or self.fields.get('S')


def _error_position(query, loc):
    """reportErrorPosition(): the "LINE n: ..." extract and the caret under the error location."""
    display_size, min_right_cut = 60, 10
    loc -= 1
    if loc < 0:
        return ''
    text = list(query)
    length = len(text)
    index_to_screen = []
    loc_line, ibeg, iend, cno = 1, 0, -1, 0
    while cno < length:
        char = text[cno]
        index_to_screen.append(cno)
        if char == '\t':
            text[cno] = ' '
        elif char in '\r\n':
            if cno < loc:
                if char == '\r' or cno == 0 or text[cno - 1] != '\r':
                    loc_line += 1
                ibeg = cno + 1
            else:
                iend = cno
                break
        cno += 1
    if iend < 0:
        iend = cno
        index_to_screen.append(cno)
    if loc > cno:
        return ''
    while len(index_to_screen) <= max(iend, loc, ibeg):
        index_to_screen.append(len(index_to_screen))
    beg_trunc = end_trunc = False
    if index_to_screen[iend] - index_to_screen[ibeg] > display_size:
        if index_to_screen[ibeg] + display_size >= index_to_screen[loc] + min_right_cut:
            while index_to_screen[iend] - index_to_screen[ibeg] > display_size:
                iend -= 1
            end_trunc = True
        else:
            while index_to_screen[loc] + min_right_cut < index_to_screen[iend]:
                iend -= 1
                end_trunc = True
            while index_to_screen[iend] - index_to_screen[ibeg] > display_size:
                ibeg += 1
                beg_trunc = True
    prefix = 'LINE %d: ' % loc_line + ('...' if beg_trunc else '')
    out = prefix + ''.join(text[ibeg:iend]) + ('...' if end_trunc else '') + '\n'
    out += ' ' * (len(prefix) + index_to_screen[loc] - index_to_screen[ibeg]) + '^\n'
    return out


def format_error(fields, verbose=False, query=None):
    """pqBuildErrorMessage3(): the text PQerrorMessage() returns for a server error."""
    severity = fields.get('S', '')
    message = fields.get('M', '')
    cursor = None
    if fields.get('P'):
        if query is not None:
            cursor = (query, int(fields['P']))
        else:
            message += ' at character %s' % fields['P']
    elif fields.get('p'):
        if fields.get('q'):
            cursor = (fields['q'], int(fields['p']))
        else:
            message += ' at character %s' % fields['p']
    if verbose and fields.get('C'):
        text = '%s:  %s: %s\n' % (severity, fields['C'], message)
    else:
        text = '%s:  %s\n' % (severity, message)
    if cursor and cursor[1] > 0:
        text += _error_position(*cursor)
    if fields.get('D'):
        text += 'DETAIL:  %s\n' % fields['D']
    if fields.get('H'):
        text += 'HINT:  %s\n' % fields['H']
    if fields.get('q'):
        text += 'QUERY:  %s\n' % fields['q']
    if fields.get('W'):
        text += 'CONTEXT:  %s\n' % fields['W']
    if verbose:
        for code, label in (('s', 'SCHEMA NAME'), ('t', 'TABLE NAME'), ('c', 'COLUMN NAME'), ('d', 'DATATYPE NAME'),
                            ('n', 'CONSTRAINT NAME')):
            if fields.get(code):
                text += '%s:  %s\n' % (label, fields[code])
        if fields.get('F') or fields.get('R'):
            where = ''
            if fields.get('R') and fields.get('F'):
                where = '%s, ' % fields['R']
            if fields.get('F'):
                where += fields['F'] + (':' + fields['L'] if fields.get('L') else '')
            text += 'LOCATION:  %s\n' % where
    return text


def _fields(payload):
    result = {}
    for part in payload.split(b'\0'):
        if len(part) > 1:
            result[chr(part[0])] = part[1:].decode('utf-8', 'replace')
    return result


class Connection(object):
    def __init__(self, host, port, user, dbname, application_name):
        self.host, self.port, self.user, self.dbname = host, port, user, dbname
        self.parameters = {}
        self.error_message = ''
        self.verbose = False
        self.closed = True
        self.transaction_status = 'I'
        self._errquery = None
        self.sock = None
        self.buffer = b''
        self._connect(application_name)

    # -- connection -----------------------------------------------------------------------------------
    def _where(self):
        host = self.host
        if host.startswith('/'):
            return 'connection to server on socket "%s/.s.PGSQL.%s" failed: ' % (host, self.port)
        try:
            socket.inet_pton(socket.AF_INET, host)
            numeric = True
        except OSError:
            try:
                socket.inet_pton(socket.AF_INET6, host)
                numeric = True
            except OSError:
                numeric = False
        if numeric:
            return 'connection to server at "%s", port %s failed: ' % (host, self.port)
        try:
            address = socket.getaddrinfo(host, None)[0][4][0]
        except OSError:
            address = None
        if address:
            return 'connection to server at "%s" (%s), port %s failed: ' % (host, address, self.port)
        return 'connection to server at "%s", port %s failed: ' % (host, self.port)

    def _connect(self, application_name):
        where = self._where()
        try:
            if self.host.startswith('/'):
                self.sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
                self.sock.connect('%s/.s.PGSQL.%s' % (self.host, self.port))
            else:
                self.sock = socket.create_connection((self.host, int(self.port)), timeout=None)
                self.sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        except OSError as error:
            hint = ('\n\tIs the server running locally and accepting connections on that socket?'
                    if self.host.startswith('/') else
                    '\n\tIs the server running on that host and accepting TCP/IP connections?')
            reason = error.strerror or str(error)
            raise WireError('%s%s%s\n' % (where, reason, hint if error.errno in (111, 2) else ''))
        params = {'user': self.user, 'database': self.dbname, 'application_name': application_name,
                  'client_encoding': 'UTF8'}
        body = struct.pack('>I', PROTOCOL_3_0)
        for key, value in params.items():
            body += key.encode() + b'\0' + str(value).encode() + b'\0'
        body += b'\0'
        self.sock.sendall(struct.pack('>I', len(body) + 4) + body)
        self.closed = False
        while True:
            kind, payload = self._message()
            if kind == b'R':
                code = struct.unpack('>I', payload[:4])[0]
                if code == 0:
                    continue
                self.close()
                raise WireError(where + 'fe_sendauth: no password supplied\n')
            elif kind == b'S':
                key, value = payload.split(b'\0')[:2]
                self.parameters[key.decode()] = value.decode()
            elif kind == b'E':
                fields = _fields(payload)
                self.close()
                raise WireError(where + format_error(fields))
            elif kind == b'Z':
                break
        if self.parameters.get('client_encoding', 'UTF8').upper() not in ('UTF8', 'UTF-8'):
            self.parameters['client_encoding'] = 'UTF8'

    # -- plumbing -------------------------------------------------------------------------------------
    def _read(self, count):
        while len(self.buffer) < count:
            chunk = self.sock.recv(65536)
            if not chunk:
                raise ConnectionError('server closed the connection unexpectedly\n'
                                      '\tThis probably means the server terminated abnormally\n'
                                      '\tbefore or while processing the request.')
            self.buffer += chunk
        data, self.buffer = self.buffer[:count], self.buffer[count:]
        return data

    def _message(self):
        header = self._read(5)
        length = struct.unpack('>I', header[1:])[0]
        return header[:1], self._read(length - 4)

    def close(self):
        if self.sock is not None and not self.closed:
            try:
                self.sock.sendall(b'X\0\0\0\4')
            except OSError:
                pass
            try:
                self.sock.close()
            except OSError:
                pass
        self.closed = True

    # -- queries --------------------------------------------------------------------------------------
    @property
    def server_version(self):
        text = self.parameters.get('server_version', '0')
        parts = [int(p) for p in ''.join(c if c.isdigit() or c == '.' else ' ' for c in text).split()[0].split('.')]
        major = parts[0]
        return major * 10000 + (parts[1] if len(parts) > 1 and major < 10 else 0) * 100 + \
            (parts[-1] if major >= 10 and len(parts) > 1 else 0)

    def query(self, sql):
        """PQexec(): returns the last Result; ``error_message`` holds PQerrorMessage() afterwards."""
        self.error_message = ''
        self._errquery = sql
        return self._send_and_collect(b'Q' + struct.pack('>I', len(sql.encode()) + 5) + sql.encode() + b'\0')

    @staticmethod
    def _frame(kind, body):
        return kind + struct.pack('>I', len(body) + 4) + body

    def _bind_execute(self, statement, params):
        """Bind (unnamed portal), Execute and Sync for text parameters (None is NULL)."""
        body = b'\0' + statement.encode() + b'\0' + struct.pack('>H', 0) + struct.pack('>H', len(params))
        for value in params:
            if value is None:
                body += struct.pack('>i', -1)
            else:
                data = str(value).encode()
                body += struct.pack('>i', len(data)) + data
        body += struct.pack('>H', 0)
        return (self._frame(b'B', body) + self._frame(b'D', b'P\0')
                + self._frame(b'E', b'\0' + struct.pack('>I', 0)) + self._frame(b'S', b''))

    def query_params(self, sql, params):
        """PQexecParams(): one parameterised statement through the extended protocol, text parameters."""
        self.error_message = ''
        self._errquery = sql
        parse = self._frame(b'P', b'\0' + sql.encode() + b'\0' + struct.pack('>H', 0))
        return self._send_and_collect(parse + self._bind_execute('', params))

    def prepare(self, name, sql):
        """PQprepare(): a named prepared statement."""
        self.error_message = ''
        self._errquery = sql
        parse = self._frame(b'P', name.encode() + b'\0' + sql.encode() + b'\0' + struct.pack('>H', 0))
        return self._send_and_collect(parse + self._frame(b'S', b''))

    def query_prepared(self, name, params):
        """PQexecPrepared()."""
        self.error_message = ''
        self._errquery = None
        return self._send_and_collect(self._bind_execute(name, params))

    def copy_in(self, sql, chunks):
        """COPY ... FROM STDIN fed from ``chunks`` (bytes). Returns the final Result."""
        self.error_message = ''
        self._errquery = sql
        try:
            self.sock.sendall(self._frame(b'Q', sql.encode() + b'\0'))
            while True:
                kind, payload = self._message()
                if kind == b'G':
                    break
                if kind == b'E':
                    failed = Result()
                    failed.status = 'error'
                    failed.fields = _fields(payload)
                    self.error_message = format_error(failed.fields, self.verbose, self._errquery)
                    while self._message()[0] != b'Z':
                        pass
                    return failed
                if kind == b'Z':
                    break
            for chunk in chunks:
                self.sock.sendall(self._frame(b'd', chunk))
            self.sock.sendall(self._frame(b'c', b''))
        except (ConnectionError, OSError) as error:
            self.closed = True
            failed = Result()
            failed.status = 'error'
            self.error_message = str(error) + '\n'
            return failed
        return self._collect()

    def _send_and_collect(self, data):
        try:
            self.sock.sendall(data)
        except OSError as error:
            self.closed = True
            result = Result()
            result.status = 'error'
            self.error_message = 'could not send data to server: %s\n' % (error.strerror or error)
            return result
        return self._collect()

    def _collect(self):
        result = Result()
        last = None
        try:
            while True:
                kind, payload = self._message()
                if kind == b'T':
                    count = struct.unpack('>H', payload[:2])[0]
                    names, position = [], 2
                    for _ in range(count):
                        end = payload.index(b'\0', position)
                        names.append(payload[position:end].decode('utf-8', 'replace'))
                        position = end + 1 + 18
                    result.columns = names
                    result.status = 'tuples'
                elif kind == b'D':
                    count = struct.unpack('>H', payload[:2])[0]
                    row, position = [], 2
                    for _ in range(count):
                        size = struct.unpack('>i', payload[position:position + 4])[0]
                        position += 4
                        if size < 0:
                            row.append(None)
                        else:
                            row.append(payload[position:position + size].decode('utf-8', 'replace'))
                            position += size
                    result.rows.append(row)
                elif kind == b'C':
                    result.tag = payload.rstrip(b'\0').decode()
                    if result.status != 'tuples':
                        result.status = 'command'
                    last = result
                    result = Result()
                elif kind == b'E':
                    result = Result()
                    result.status = 'error'
                    result.fields = _fields(payload)
                    self.error_message = format_error(result.fields, self.verbose, self._errquery)
                    last = result
                elif kind == b'N':
                    fields = _fields(payload)
                    import sys
                    sys.stderr.write(format_error(fields, self.verbose, self._errquery))
                elif kind == b'S':
                    key, value = payload.split(b'\0')[:2]
                    self.parameters[key.decode()] = value.decode()
                elif kind == b'Z':
                    self.transaction_status = payload[:1].decode()
                    break
        except (ConnectionError, OSError) as error:
            self.closed = True
            failed = Result()
            failed.status = 'error'
            self.error_message = str(error) + '\n'
            return failed
        if last is None:
            last = Result()
        return last


def escape_identifier(text):
    return '"' + text.replace('"', '""') + '"'


def string_literal(text, existing=''):
    """appendStringLiteralConn(): E'' with doubled backslashes only when the text contains a backslash."""
    if '\\' in text:
        lead = ' ' if existing and not existing.endswith(' ') else ''
        return lead + "E'" + text.replace('\\', '\\\\').replace("'", "''") + "'"
    return "'" + text.replace("'", "''") + "'"
