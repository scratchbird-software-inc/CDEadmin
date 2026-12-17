##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Native interactive SQL terminal for PostgreSQL: the PSQL tool without the ``psql`` program.

The tool panel runs this in a terminal (a pty behind xterm.js) exactly where it used to run ``psql``. It reads
statements and backslash commands, runs them through psycopg and prints the results the way ``psql`` does:
aligned, unaligned, CSV and expanded layouts, command tags, notices, ``\\timing``, ``\\x``, ``\\pset``, variables,
the ``\\d`` family and a few others (see ``HELP``). Written from the PostgreSQL documentation and system catalogs
(clean room).

Not supported, and said so when tried: shell escapes (``\\!`` is never run), the pager, ``\\e`` editors, large
objects, ``\\crosstabview`` and ``\\h`` SQL help. Reading and writing local files (``\\i``, ``\\o``, ``\\copy``)
is on only when the host sets ``CDEADMIN_PSQL_LOCAL_FILES=1`` (a desktop session, not a shared server).
"""
import csv
import io
import os
import re
import sys
import time

NUMERIC_TYPES = frozenset({20, 21, 23, 700, 701, 1700, 26, 790})      # int8 int2 int4 float4 float8 numeric oid money
PROMPT_CONTINUATION = {'': '-', "'": "'", '"': '"', '$': '$', '*': '*', '(': '('}


# ---------------------------------------------------------------------------------------------------------
# input scanning
# ---------------------------------------------------------------------------------------------------------
class Scanner:
    """Splits typed input into statements the way ``psql`` does: a statement ends at a ``;`` that is outside quotes,
    dollar quotes and comments. State carries over between lines (``state`` names what is still open)."""

    def __init__(self):
        self.buffer = ''
        self.state = ''          # '' | "'" | '"' | '$' | '*' (block comment)
        self._dollar = ''
        self._depth = 0
        self._parens = 0

    @property
    def pending(self):
        return bool(self.buffer.strip()) or self.state != ''

    def reset(self):
        self.__init__()

    def feed(self, line):
        """Add one line; returns ``(statements, meta)``: the complete statements, and a backslash command found
        outside quotes (its text, without the leading backslash) or ``None``."""
        statements, meta = [], None
        text = line + '\n'
        index, start = 0, 0
        out = self.buffer
        while index < len(text):
            char = text[index]
            if self.state == "'":
                if char == "'":
                    if text[index + 1:index + 2] == "'":
                        index += 1
                    else:
                        self.state = ''
                elif char == '\\' and self._escape:
                    index += 1
            elif self.state == '"':
                if char == '"':
                    if text[index + 1:index + 2] == '"':
                        index += 1
                    else:
                        self.state = ''
            elif self.state == '$':
                if text.startswith(self._dollar, index):
                    index += len(self._dollar) - 1
                    self.state = ''
            elif self.state == '*':
                if text.startswith('/*', index):
                    self._depth += 1
                    index += 1
                elif text.startswith('*/', index):
                    self._depth -= 1
                    index += 1
                    if self._depth == 0:
                        self.state = ''
            else:
                if char == "'":
                    self.state = "'"
                    previous = text[index - 1] if index else (self.buffer[-1:] if self.buffer else '')
                    before = text[index - 2] if index > 1 else ''
                    self._escape = previous in 'eE' and not (before.isalnum() or before == '_')
                elif char == '"':
                    self.state = '"'
                elif char == '$':
                    match = re.match(r'\$([A-Za-z_\u0080-\uffff][\w\u0080-\uffff]*)?\$', text[index:index + 80])
                    if match:
                        self.state, self._dollar = '$', match.group(0)
                        index += len(self._dollar) - 1
                elif text.startswith('--', index):
                    end = text.find('\n', index)
                    out += text[start:index]
                    index = (len(text) if end < 0 else end) - 1
                    start = index + 1
                elif text.startswith('/*', index):
                    self.state, self._depth = '*', 1
                    index += 1
                elif char == '(':
                    self._parens += 1
                elif char == ')':
                    self._parens = max(0, self._parens - 1)
                elif char == ';' and self._parens == 0:
                    out += text[start:index + 1]
                    if out.strip(' \t\r\n;'):
                        statements.append(out.strip())
                    out, start = '', index + 1
                elif char == '\\':
                    out += text[start:index]
                    meta = text[index + 1:].rstrip('\r\n')
                    start = len(text)
                    index = len(text)
                    break
            index += 1
        out += text[start:] if meta is None else ''
        self.buffer = out if out.strip() or self.state else ''
        return statements, meta


Scanner._escape = False


# ---------------------------------------------------------------------------------------------------------
# result formatting
# ---------------------------------------------------------------------------------------------------------
class Settings:
    def __init__(self):
        self.format = 'aligned'          # aligned | unaligned | csv
        self.border = 1
        self.expanded = False
        self.null = ''
        self.fieldsep = '|'
        self.recordsep = '\n'
        self.tuples_only = False
        self.title = None
        self.footer = True
        self.timing = False
        self.csv_fieldsep = ','


def _cell(value, null):
    if value is None:
        return null
    if isinstance(value, bool):
        return 't' if value else 'f'
    if isinstance(value, (bytes, bytearray, memoryview)):
        return '\\x' + bytes(value).hex()
    if isinstance(value, (list, tuple)):
        return '{' + ','.join(_cell(item, 'NULL') for item in value) + '}'
    return str(value)


def _lines(text):
    return text.split('\n') if text else ['']


def _width(text):
    return max(len(line) for line in _lines(text))


def format_result(names, oids, rows, settings, title=None):
    """The text ``psql`` prints for one result set."""
    cells = [[_cell(value, settings.null) for value in row] for row in rows]
    title = title if title is not None else settings.title
    if settings.format == 'csv':
        buffer = io.StringIO()
        writer = csv.writer(buffer, delimiter=settings.csv_fieldsep, lineterminator='\n')
        if not settings.tuples_only:
            writer.writerow(names)
        writer.writerows(cells)
        return buffer.getvalue()
    if settings.format == 'unaligned':
        lines = []
        if title and not settings.tuples_only:
            lines.append(title)
        if settings.expanded:
            for number, row in enumerate(cells, 1):
                if number > 1:
                    lines.append('')
                lines.extend('%s%s%s' % (name, settings.fieldsep, value) for name, value in zip(names, row))
        else:
            if not settings.tuples_only:
                lines.append(settings.fieldsep.join(names))
            lines.extend(settings.fieldsep.join(row) for row in cells)
        if settings.footer and not settings.tuples_only:
            lines.append('(%d row%s)' % (len(rows), '' if len(rows) == 1 else 's'))
        return '\n'.join(lines) + '\n'
    numeric = [oid in NUMERIC_TYPES for oid in oids]
    if settings.expanded:
        return _expanded(names, numeric, cells, settings, title, len(rows))
    return _aligned(names, numeric, cells, settings, title, len(rows))


def _center(text, width):
    extra = width - len(text)
    left = extra // 2
    return ' ' * left + text + ' ' * (extra - left)


def _aligned(names, numeric, cells, settings, title, count):
    widths = [max([_width(name)] + [_width(row[i]) for row in cells]) for i, name in enumerate(names)]
    border = settings.border
    lead = '| ' if border == 2 else (' ' if border == 1 else '')
    trail = ' |' if border == 2 else ''
    separator = ' | ' if border >= 1 else ' '
    if border == 2:
        rule = '+-' + '-+-'.join('-' * w for w in widths) + '-+'
    elif border == 1:
        rule = '-' + '-+-'.join('-' * w for w in widths) + '-'
    else:
        rule = ' '.join('-' * w for w in widths)
    total = sum(widths) + len(separator) * (len(widths) - 1) + len(lead) + len(trail)
    out = []
    if title and not settings.tuples_only:
        out.append(_center(title, total))
    if not settings.tuples_only:
        if border == 2:
            out.append(rule)
        out.append(lead + separator.join(_center(name, widths[i]) for i, name in enumerate(names)) + trail)
        out.append(rule)
    for row in cells:
        pieces = [_lines(value) for value in row]
        for line_number in range(max(len(lines) for lines in pieces) if pieces else 1):
            parts = []
            for i, lines in enumerate(pieces):
                text = lines[line_number] if line_number < len(lines) else ''
                more = line_number + 1 < len(lines)
                last = i == len(pieces) - 1
                if numeric[i]:
                    cell = text.rjust(widths[i])
                elif last and border != 2 and not more:
                    cell = text
                else:
                    cell = text.ljust(widths[i])
                if more and border != 2:
                    cell += '+'
                parts.append(cell)
            out.append(lead + separator.join(parts) + trail)
    if border == 2:
        out.append(rule)
    if settings.footer and not settings.tuples_only:
        out.append('(%d row%s)' % (count, '' if count == 1 else 's'))
        out.append('')
    return '\n'.join(out) + '\n'


def _expanded(names, numeric, cells, settings, title, count):
    name_width = max([_width(name) for name in names] + [0])
    out = []
    if title and not settings.tuples_only:
        out.append(title)
    if not cells:
        return '\n'.join(out + (['(0 rows)', ''] if settings.footer and not settings.tuples_only else [])) + '\n'
    value_width = max([_width(v) for row in cells for v in row] + [0])
    for number, row in enumerate(cells, 1):
        if not settings.tuples_only:
            label = '-[ RECORD %d ]' % number
            out.append(label + '-' * max(1, name_width + 3 + value_width - len(label) + (1 if settings.border else 0)))
        for name, value in zip(names, row):
            lines = _lines(value)
            for k, text in enumerate(lines):
                head = name.ljust(name_width) if k == 0 else ' ' * name_width
                mark = '+' if k + 1 < len(lines) else ''
                out.append('%s | %s%s' % (head, text, mark) if settings.border else '%s %s%s' % (head, text, mark))
    return '\n'.join(out) + '\n'


# ---------------------------------------------------------------------------------------------------------
# the shell
# ---------------------------------------------------------------------------------------------------------
HELP = r"""General
  \q                     quit this terminal          \conninfo        show the connection
  \c [DB [USER]]         connect to another database \password [USER]  change a password
Informational (S adds system objects, + adds detail)
  \d[S+] [NAME]          list relations, or describe one   \l[+]  list databases
  \dt \dv \dm \di \ds [S+] [PATTERN]   tables, views, materialized views, indexes, sequences
  \dn \df \du \dg \dx \db \dT \dp [PATTERN]  schemas, functions, roles, extensions, tablespaces, types, privileges
  \sf FUNCTION  \sv VIEW  show a definition
Query buffer and output
  \g [FILE]  run the buffer      \gx  run it expanded       \r  clear the buffer      \p  show the buffer
  \x [on|off|auto]  expanded     \a  aligned/unaligned      \t  tuples only             \timing [on|off]
  \pset [NAME [VALUE]]  format aligned|unaligned|csv, border 0|1|2, null, fieldsep, expanded, tuples_only, title
Variables and scripts
  \set [NAME [VALUE]]  \unset NAME  \echo TEXT  \qecho TEXT  \warn TEXT  \watch [SECONDS]
  \i FILE  \o [FILE]  \copy ...    (only in a desktop session)
"""


DISPLAY_SIZE = 60        # psql's width for the query line shown under an error
MIN_RIGHT_CUT = 10       # and the context it keeps to the right of the error


def error_context(query, position):
    """The ``LINE n: ...`` line and the caret line ``psql`` prints under an error that has a position (1-based, in characters).

    A long line is cut around the error the way psql cuts it, with ``...`` marking each cut."""
    if not query or not position or position < 1 or position > len(query) + 1:
        return ''
    offset = position - 1
    start = query.rfind('\n', 0, offset) + 1
    end = query.find('\n', offset)
    end = len(query) if end < 0 else end
    line_number = query.count('\n', 0, offset) + 1
    line = query[start:end]
    column = offset - start
    left = right = False
    begin, finish = 0, len(line)
    if finish - begin > DISPLAY_SIZE:
        if column + MIN_RIGHT_CUT > DISPLAY_SIZE:
            begin += column + MIN_RIGHT_CUT - DISPLAY_SIZE
            left = True
        if finish - begin > DISPLAY_SIZE:
            finish = begin + DISPLAY_SIZE
            right = True
    shown = line[begin:finish].replace('\t', ' ')
    head = 'LINE %d: ' % line_number
    text = head + ('...' if left else '') + shown + ('...' if right else '')
    caret = ' ' * (len(head) + (3 if left else 0) + column - begin) + '^'
    return text + '\n' + caret


class Quit(Exception):
    pass


def split_command(text):
    """The command name and the rest of a backslash line. Letters make the name; ``S`` and ``+`` that follow a
    ``\\d`` command are modifiers and stay with the rest."""
    text = text.strip()
    match = re.match(r'[A-Za-z]+|[?!]', text)
    if not match:
        return text[:1], text[1:].strip()
    return match.group(0), text[match.end():]


def split_modifiers(rest):
    """Leading ``S`` / ``+`` modifiers of a ``\\d`` command, and what follows them."""
    rest = rest.lstrip()
    end = 0
    while end < len(rest) and rest[end] in 'S+':
        end += 1
    return rest[:end], rest[end:].strip()


class Shell:
    def __init__(self, connection, *, reader, out, err=None, local_files=False, connect=None, interactive=False):
        self.c = connection
        self.read = reader
        self.out = out
        self.err = err or out
        self.local_files = local_files
        self.connect = connect
        self.interactive = interactive
        self.settings = Settings()
        self.variables = {'VERBOSITY': 'default', 'ON_ERROR_STOP': 'off'}
        self.scanner = Scanner()
        self.last_query = ''
        self.output_file = None
        self.auto_expanded = False
        self.copy_script = None
        self._notices = []
        self.c.autocommit = True
        self.c.add_notice_handler(self._notice)
        self.refresh()

    # ----------------------------------------------------------------- plumbing
    def refresh(self):
        info = self.c.info
        self.dbname, self.user = info.dbname, info.user
        row = self.c.execute("SELECT current_setting('is_superuser') = 'on', version()").fetchone()
        self.superuser, self.version_text = row[0], row[1]

    def _notice(self, diag):
        severity = diag.severity or 'NOTICE'
        self._notices.append('%s:  %s' % (severity, diag.message_primary))

    def write(self, text):
        (self.output_file or self.out).write(text)

    def warn(self, text):
        self.err.write(text + ('' if text.endswith('\n') else '\n'))

    def prompt(self):
        status = self.c.info.transaction_status
        mark = {1: '*', 2: '*', 3: '!'}.get(int(status), '') if hasattr(status, '__int__') else ''
        if self.scanner.pending:
            state = PROMPT_CONTINUATION.get(self.scanner.state, '-')
            return '%s%s%s ' % (self.dbname, state, '#' if self.superuser else '>')
        return '%s=%s%s ' % (self.dbname, mark, '#' if self.superuser else '>')

    def banner(self):
        short = self.version_text.split(',')[0]
        self.write('Native SQL terminal (%s)\nType "\\?" for help, "\\q" to quit.\n\n' % short)

    # ----------------------------------------------------------------- the loop
    def run(self):
        if self.interactive:
            self.banner()
        while True:
            try:
                line = self.read(self.prompt())
            except EOFError:
                if self.interactive:
                    self.write('\\q\n')
                return 0
            except KeyboardInterrupt:
                self.scanner.reset()
                self.write('\n')
                continue
            try:
                self.handle_line(line)
            except Quit:
                return 0
            except KeyboardInterrupt:
                try:
                    self.c.cancel()
                except Exception:      # noqa: BLE001
                    pass
                self.warn('Cancel request sent')

    def handle_line(self, line):
        if not self.scanner.pending and line.lstrip().startswith('\\'):
            self.meta(line.lstrip()[1:])
            return
        statements, meta = self.scanner.feed(self.interpolate(line) if not self.scanner.pending else line)
        for statement in statements:
            self.execute(statement)
        if meta is not None:
            self.meta(meta)

    # ----------------------------------------------------------------- variables
    def interpolate(self, line):
        """Replace ``:name``, ``:'name'`` and ``:"name"`` with the variable's value, as ``psql`` does."""
        return re.sub(r"(?<![:\w]):(?:'(\w+)'|\"(\w+)\"|(\w+))", self._sub, line)

    def _sub(self, match):
        quoted_literal, quoted_ident, plain = match.group(1), match.group(2), match.group(3)
        name = quoted_literal or quoted_ident or plain
        if name not in self.variables:
            return match.group(0)
        value = self.variables[name]
        if quoted_literal:
            return "'" + value.replace("'", "''") + "'"
        if quoted_ident:
            return '"' + value.replace('"', '""') + '"'
        return value

    # ----------------------------------------------------------------- statements
    def execute(self, statement, expanded=None):
        self.last_query = statement
        started = time.monotonic()
        self._notices.clear()
        try:
            if re.match(r'\s*COPY\b.*\bFROM\s+STDIN\b', statement, re.IGNORECASE | re.DOTALL):
                self.copy_in(statement)
                return True
            with self.c.cursor() as cursor:
                if re.match(r'\s*COPY\b.*\bTO\s+STDOUT\b', statement, re.IGNORECASE | re.DOTALL):
                    self.copy_out(cursor, statement)
                else:
                    cursor.execute(statement)
                    self.show(cursor, expanded)
        except KeyboardInterrupt:
            raise
        except Exception as error:      # noqa: BLE001 - reported the way psql reports it
            self.flush_notices()
            self.report(error, statement)
            if self.variables.get('ON_ERROR_STOP') == 'on':
                raise Quit() from error
            return False
        self.flush_notices()
        if self.settings.timing:
            self.write('Time: %.3f ms\n' % ((time.monotonic() - started) * 1000))
        return True

    def flush_notices(self):
        for text in self._notices:
            self.warn(text)
        self._notices.clear()

    def report(self, error, query=None):
        diag = getattr(error, 'diag', None)
        message = diag.message_primary if diag is not None and diag.message_primary else str(error).strip()
        severity = (diag.severity if diag is not None and diag.severity else 'ERROR')
        self.warn('%s:  %s' % (severity, message))
        if diag is not None:
            try:
                position = int(diag.statement_position) if diag.statement_position else 0
            except (TypeError, ValueError):
                position = 0
            context = error_context(query, position)
            if context:
                self.warn(context)
            if diag.message_detail:
                self.warn('DETAIL:  %s' % diag.message_detail)
            if diag.message_hint:
                self.warn('HINT:  %s' % diag.message_hint)

    def show(self, cursor, expanded=None):
        results = 0
        while True:
            if cursor.description:
                settings = self.settings
                if expanded is not None or self.auto_expanded:
                    settings = _copy_settings(settings)
                    settings.expanded = True if expanded is None else expanded
                names = [column.name for column in cursor.description]
                oids = [column.type_code for column in cursor.description]
                self.write(format_result(names, oids, cursor.fetchall(), settings))
            else:
                tag = cursor.statusmessage
                if tag and not self.settings.tuples_only:
                    self.write(tag + '\n')
            results += 1
            if not cursor.nextset():
                break

    # ----------------------------------------------------------------- COPY on the terminal
    def copy_out(self, cursor, statement):
        with cursor.copy(statement) as copy:
            for chunk in copy:
                self.write(bytes(chunk).decode('utf8', errors='replace'))

    def copy_in(self, statement):
        self.write('Enter data to be copied followed by a newline.\nEnd with a backslash and a period on a line by itself, or an EOF signal.\n')
        with self.c.cursor() as cursor:
            with cursor.copy(re.sub(r'\bstdin\b', 'STDIN', statement.rstrip().rstrip(';'), count=1, flags=re.IGNORECASE)) as copy:
                while True:
                    try:
                        line = self.read('>> ')
                    except EOFError:
                        break
                    if line.rstrip('\r') == '\\.':
                        break
                    copy.write((line + '\n').encode('utf8'))
        self.write('COPY\n')

    # ----------------------------------------------------------------- backslash commands
    def meta(self, text):
        name, rest = split_command(text)
        alias = {'?': 'help', '!': 'shell'}.get(name, name)
        handler = getattr(self, 'cmd_' + alias, None)
        if handler is None and len(name) > 1 and name[0] == 'd':
            # \dS, \dtS+ ...: a \d command followed by modifiers
            short = name[:2]
            if hasattr(self, 'cmd_' + short) and short != name:
                handler, rest = getattr(self, 'cmd_' + short), name[2:] + rest
            else:
                handler, rest = self.cmd_d, name[1:] + rest
        if handler is None:
            self.warn('invalid command \\%s\nTry \\? for help.' % name)
            return
        try:
            handler(rest.strip() if not (name[:1] == 'd' and rest[:1] in ('S', '+')) else rest)
        except Quit:
            raise
        except KeyboardInterrupt:
            raise
        except Exception as error:      # noqa: BLE001
            self.report(error)

    def cmd_q(self, rest):
        raise Quit()

    cmd_quit = cmd_q

    def cmd_help(self, rest):
        self.write(HELP)

    def cmd_shell(self, rest):
        self.warn('\\! is not available: the native terminal does not run shell commands.')

    def cmd_h(self, rest):
        self.write('SQL command help is not built into the native terminal; see the PostgreSQL documentation for the command.\n')

    def cmd_e(self, rest):
        self.warn('\\e is not available: there is no external editor in the native terminal.')

    cmd_ef = cmd_ev = cmd_e

    def cmd_conninfo(self, rest):
        info = self.c.info
        self.write('You are connected to database "%s" as user "%s" on host "%s" at port "%s".\n' % (
            info.dbname, info.user, info.host, info.port))

    def cmd_c(self, rest):
        parts = rest.split()
        if self.connect is None:
            self.warn('\\c is not available here.')
            return
        dbname = parts[0] if parts and parts[0] != '-' else self.dbname
        user = parts[1] if len(parts) > 1 else None
        new = self.connect(dbname, user)
        self.c.close()
        self.c = new
        self.c.autocommit = True
        self.c.add_notice_handler(self._notice)
        self.refresh()
        self.write('You are now connected to database "%s" as user "%s".\n' % (self.dbname, self.user))

    cmd_connect = cmd_c

    def cmd_password(self, rest):
        import getpass
        user = rest.strip() or self.user
        first = getpass.getpass('Enter new password for user "%s": ' % user)
        if first != getpass.getpass('Enter it again: '):
            self.warn('Passwords didn\'t match.')
            return
        hashed = self.c.pgconn.encrypt_password(first.encode('utf8'), user.encode('utf8')).decode('ascii')
        from psycopg import sql
        self.c.execute(sql.SQL('ALTER ROLE {} PASSWORD {}').format(sql.Identifier(user), sql.Literal(hashed)))

    def cmd_g(self, rest):
        if not self.last_query and not self.scanner.buffer.strip():
            self.warn('Query buffer is empty.')
            return
        query = self.scanner.buffer.strip() or self.last_query
        self.scanner.reset()
        if rest and self.local_files:
            self.with_output(rest.strip(), lambda: self.execute(query))
        elif rest:
            self.warn('\\g with a file is only available in a desktop session.')
        else:
            self.execute(query)

    def cmd_gx(self, rest):
        query = self.scanner.buffer.strip() or self.last_query
        self.scanner.reset()
        if query:
            self.execute(query, expanded=True)

    def cmd_r(self, rest):
        self.scanner.reset()
        self.write('Query buffer reset (cleared).\n')

    cmd_reset = cmd_r

    def cmd_p(self, rest):
        self.write((self.scanner.buffer or self.last_query) + '\n')

    def cmd_x(self, rest):
        value = rest.strip().lower()
        if value == 'auto':
            self.auto_expanded = True
            self.write('Expanded display is used automatically.\n')
            return
        self.auto_expanded = False
        self.settings.expanded = (not self.settings.expanded) if not value else value in ('on', 'true', 't', '1')
        self.write('Expanded display is %s.\n' % ('on' if self.settings.expanded else 'off'))

    def cmd_a(self, rest):
        self.settings.format = 'unaligned' if self.settings.format == 'aligned' else 'aligned'
        self.write('Output format is %s.\n' % self.settings.format)

    def cmd_t(self, rest):
        value = rest.strip().lower()
        self.settings.tuples_only = (not self.settings.tuples_only) if not value else value in ('on', 'true', 't', '1')
        self.write('Tuples only is %s.\n' % ('on' if self.settings.tuples_only else 'off'))

    def cmd_timing(self, rest):
        value = rest.strip().lower()
        self.settings.timing = (not self.settings.timing) if not value else value in ('on', 'true', 't', '1')
        self.write('Timing is %s.\n' % ('on' if self.settings.timing else 'off'))

    def cmd_pset(self, rest):
        parts = rest.split(None, 1)
        if not parts:
            for key in ('format', 'border', 'expanded', 'null', 'fieldsep', 'tuples_only', 'title'):
                self.write('%s: %s\n' % (key, getattr(self.settings, key)))
            return
        name, value = parts[0], (parts[1].strip().strip("'") if len(parts) > 1 else None)
        s = self.settings
        if name == 'format':
            if value not in ('aligned', 'unaligned', 'csv'):
                self.warn('\\pset: allowed formats are aligned, unaligned, csv')
                return
            s.format = value
        elif name == 'border':
            if value not in ('0', '1', '2'):
                self.warn('\\pset: border is 0, 1 or 2')
                return
            s.border = int(value)
        elif name == 'null':
            s.null = value or ''
        elif name in ('fieldsep', 'csv_fieldsep'):
            if name == 'csv_fieldsep':
                s.csv_fieldsep = value or ','
            else:
                s.fieldsep = value if value is not None else '|'
        elif name in ('expanded', 'x'):
            s.expanded = value in (None, 'on', 'true', 't', '1') if value is not None else not s.expanded
        elif name == 'tuples_only':
            s.tuples_only = value in (None, 'on', 'true', 't', '1')
        elif name == 'title':
            s.title = value
        elif name == 'footer':
            s.footer = value in (None, 'on', 'true', 't', '1')
        elif name in ('pager', 'linestyle', 'unicode_border_linestyle', 'columns'):
            pass      # accepted: there is no pager and the layout is ASCII
        else:
            self.warn('\\pset: unknown option: %s' % name)
            return
        self.write('Output format is %s.\n' % s.format if name == 'format' else '')

    def cmd_set(self, rest):
        parts = rest.split(None, 1)
        if not parts:
            for key in sorted(self.variables):
                self.write('%s = \'%s\'\n' % (key, self.variables[key]))
            return
        self.variables[parts[0]] = parts[1].strip().strip("'") if len(parts) > 1 else ''

    def cmd_unset(self, rest):
        self.variables.pop(rest.strip(), None)

    def cmd_echo(self, rest):
        self.write(self.interpolate(rest) + '\n')

    cmd_qecho = cmd_echo

    def cmd_warn(self, rest):
        self.warn(self.interpolate(rest))

    def cmd_watch(self, rest):
        query = self.scanner.buffer.strip() or self.last_query
        if not query:
            self.warn('Query buffer is empty.')
            return
        self.scanner.reset()
        seconds = float(rest.split()[0]) if rest.split() else 2.0
        try:
            while True:
                self.write('%s (every %gs)\n\n' % (time.strftime('%c'), seconds))
                if not self.execute(query):
                    return
                time.sleep(seconds)
        except KeyboardInterrupt:
            self.write('\n')

    # ----------------------------------------------------------------- files (desktop only)
    def _files_allowed(self, name):
        if not self.local_files:
            self.warn('\\%s reads or writes files on this machine and is only available in a desktop session.' % name)
            return False
        return True

    def with_output(self, path, action):
        previous = self.output_file
        try:
            with open(path, 'w', encoding='utf8') as handle:
                self.output_file = handle
                action()
        finally:
            self.output_file = previous

    def cmd_o(self, rest):
        if not self._files_allowed('o'):
            return
        if self.output_file is not None:
            self.output_file.close()
            self.output_file = None
        if rest.strip():
            self.output_file = open(rest.strip(), 'w', encoding='utf8')

    def cmd_i(self, rest):
        if not self._files_allowed('i'):
            return
        with open(rest.strip(), encoding='utf8') as handle:
            for line in handle.read().splitlines():
                self.handle_line(line)
        self.scanner.reset()

    cmd_include = cmd_i

    def cmd_copy(self, rest):
        if not self._files_allowed('copy'):
            return
        match = re.match(r"\s*(.+?)\s+(FROM|TO)\s+'((?:[^']|'')*)'\s*(.*)$", rest.strip().rstrip(';'), re.IGNORECASE | re.DOTALL)
        if not match:
            self.warn('\\copy: expected  \\copy TABLE|(QUERY) FROM|TO \'file\' [WITH (...)]')
            return
        target, direction, path, options = match.group(1), match.group(2).upper(), match.group(3).replace("''", "'"), match.group(4)
        statement = 'COPY %s %s %s %s' % (target, direction, 'STDIN' if direction == 'FROM' else 'STDOUT', options)
        with self.c.cursor() as cursor:
            if direction == 'FROM':
                with open(path, 'rb') as source, cursor.copy(statement) as copy:
                    while True:
                        chunk = source.read(1 << 20)
                        if not chunk:
                            break
                        copy.write(chunk)
            else:
                with open(path, 'wb') as sink, cursor.copy(statement) as copy:
                    for chunk in copy:
                        sink.write(bytes(chunk))
            self.write('COPY %s\n' % (cursor.rowcount if cursor.rowcount is not None and cursor.rowcount >= 0 else ''))

    # ----------------------------------------------------------------- catalog commands
    def catalog(self, sql_text, params=(), title=None):
        with self.c.cursor() as cursor:
            cursor.execute(sql_text, params)
            names = [column.name for column in cursor.description]
            oids = [column.type_code for column in cursor.description]
            self.write(format_result(names, oids, cursor.fetchall(), self.settings, title=title))

    @staticmethod
    def pattern(text):
        """A ``psql`` name pattern (``*`` any, ``?`` one, ``schema.name``) as ``(schema_regex, name_regex)``."""
        text = text.strip()
        if not text:
            return None, None

        def regex(part):
            if part.startswith('"') and part.endswith('"'):
                return '^(' + re.escape(part[1:-1].replace('""', '"')) + ')$'
            return '^(' + ''.join('.*' if ch == '*' else '.' if ch == '?' else re.escape(ch.lower()) for ch in part) + ')$'
        if '.' in text and not text.startswith('"'):
            schema, _, name = text.partition('.')
            return regex(schema), regex(name)
        return None, regex(text)

    def _relations(self, kinds, modifiers, rest, title):
        schema, name = self.pattern(rest)
        system = 'S' in modifiers
        detail = '+' in modifiers
        size = ", pg_catalog.pg_size_pretty(pg_catalog.pg_table_size(c.oid)) AS \"Size\"" if detail else ''
        self.catalog(f"""SELECT n.nspname AS "Schema", c.relname AS "Name",
                   CASE c.relkind WHEN 'r' THEN 'table' WHEN 'v' THEN 'view' WHEN 'm' THEN 'materialized view' WHEN 'i' THEN 'index'
                        WHEN 'S' THEN 'sequence' WHEN 't' THEN 'TOAST table' WHEN 'f' THEN 'foreign table'
                        WHEN 'p' THEN 'partitioned table' WHEN 'I' THEN 'partitioned index' END AS "Type",
                   pg_catalog.pg_get_userbyid(c.relowner) AS "Owner"{size}
                FROM pg_catalog.pg_class c JOIN pg_catalog.pg_namespace n ON n.oid = c.relnamespace
                WHERE c.relkind = ANY(%s)
                  AND (%s OR (n.nspname <> 'information_schema' AND n.nspname !~ '^pg_'))
                  AND (%s::text IS NULL OR n.nspname ~ %s::text)
                  AND (%s::text IS NULL OR c.relname ~ %s::text)
                  AND (%s::text IS NOT NULL OR %s OR pg_catalog.pg_table_is_visible(c.oid))
                ORDER BY 1, 2""", (kinds, system, schema, schema, name, name, schema, system), title=title)

    def cmd_d(self, rest):
        modifiers, rest = split_modifiers(rest)
        if not rest:
            return self._relations(list('rvmpSf'), modifiers, '', 'List of relations')
        row = self.c.execute('SELECT to_regclass(%s)::oid', (rest,)).fetchone()
        if row and row[0]:
            return self.describe(row[0], '+' in modifiers)
        schema, name = self.pattern(rest)
        found = self.c.execute("""SELECT c.oid FROM pg_catalog.pg_class c JOIN pg_catalog.pg_namespace n ON n.oid = c.relnamespace
                                  WHERE c.relkind IN ('r','v','m','i','S','f','p','I')
                                    AND (%s::text IS NULL OR n.nspname ~ %s::text) AND c.relname ~ %s::text
                                    AND n.nspname <> 'information_schema' AND n.nspname !~ '^pg_' ORDER BY 1""",
                               (schema, schema, name)).fetchall()
        if not found:
            self.warn('Did not find any relation named "%s".' % rest)
            return
        for (oid,) in found:
            self.describe(oid, '+' in modifiers)

    def _listing(self, kinds, rest):
        modifiers, rest = split_modifiers(rest)
        self._relations(kinds, modifiers, rest, 'List of relations')

    def cmd_dt(self, rest):
        self._listing(['r', 'p'], rest)

    def cmd_dv(self, rest):
        self._listing(['v'], rest)

    def cmd_dm(self, rest):
        self._listing(['m'], rest)

    def cmd_di(self, rest):
        self._listing(['i', 'I'], rest)

    def cmd_ds(self, rest):
        self._listing(['S'], rest)

    def cmd_l(self, rest):
        detail = ', pg_catalog.pg_size_pretty(pg_catalog.pg_database_size(d.datname)) AS "Size"' if '+' in rest else ''
        self.catalog(f"""SELECT d.datname AS "Name", pg_catalog.pg_get_userbyid(d.datdba) AS "Owner",
                    pg_catalog.pg_encoding_to_char(d.encoding) AS "Encoding", d.datcollate AS "Collate", d.datctype AS "Ctype",
                    pg_catalog.array_to_string(d.datacl, E'\\n') AS "Access privileges"{detail}
                 FROM pg_catalog.pg_database d ORDER BY 1""", title='List of databases')

    cmd_list = cmd_l

    def cmd_dn(self, rest):
        self.catalog("""SELECT n.nspname AS "Name", pg_catalog.pg_get_userbyid(n.nspowner) AS "Owner"
                        FROM pg_catalog.pg_namespace n WHERE n.nspname !~ '^pg_' AND n.nspname <> 'information_schema' ORDER BY 1""",
                     title='List of schemas')

    def cmd_df(self, rest):
        _, name = self.pattern(rest.replace('+', '').replace('S', ''))
        self.catalog("""SELECT n.nspname AS "Schema", p.proname AS "Name", pg_catalog.pg_get_function_result(p.oid) AS "Result data type",
                               pg_catalog.pg_get_function_arguments(p.oid) AS "Argument data types",
                               CASE p.prokind WHEN 'a' THEN 'agg' WHEN 'w' THEN 'window' WHEN 'p' THEN 'proc' ELSE 'func' END AS "Type"
                        FROM pg_catalog.pg_proc p JOIN pg_catalog.pg_namespace n ON n.oid = p.pronamespace
                        WHERE n.nspname <> 'pg_catalog' AND n.nspname <> 'information_schema'
                          AND (%s::text IS NULL OR p.proname ~ %s::text) ORDER BY 1, 2, 4""", (name, name), title='List of functions')

    def cmd_du(self, rest):
        _, name = self.pattern(rest.replace('+', '').replace('S', ''))
        self.catalog("""SELECT r.rolname AS "Role name",
                          concat_ws(', ', CASE WHEN r.rolsuper THEN 'Superuser' END, CASE WHEN NOT r.rolinherit THEN 'No inheritance' END,
                                    CASE WHEN r.rolcreaterole THEN 'Create role' END, CASE WHEN r.rolcreatedb THEN 'Create DB' END,
                                    CASE WHEN NOT r.rolcanlogin THEN 'Cannot login' END,
                                    CASE WHEN r.rolreplication THEN 'Replication' END, CASE WHEN r.rolbypassrls THEN 'Bypass RLS' END) AS "Attributes"
                        FROM pg_catalog.pg_roles r WHERE r.rolname !~ '^pg_' AND (%s::text IS NULL OR r.rolname ~ %s::text) ORDER BY 1""",
                     (name, name), title='List of roles')

    cmd_dg = cmd_du

    def cmd_dx(self, rest):
        self.catalog("""SELECT e.extname AS "Name", e.extversion AS "Version", n.nspname AS "Schema",
                               pg_catalog.obj_description(e.oid, 'pg_extension') AS "Description"
                        FROM pg_catalog.pg_extension e JOIN pg_catalog.pg_namespace n ON n.oid = e.extnamespace ORDER BY 1""",
                     title='List of installed extensions')

    def cmd_db(self, rest):
        self.catalog("""SELECT t.spcname AS "Name", pg_catalog.pg_get_userbyid(t.spcowner) AS "Owner",
                               pg_catalog.pg_tablespace_location(t.oid) AS "Location" FROM pg_catalog.pg_tablespace t ORDER BY 1""",
                     title='List of tablespaces')

    def cmd_dT(self, rest):
        _, name = self.pattern(rest.replace('+', '').replace('S', ''))
        self.catalog("""SELECT n.nspname AS "Schema", pg_catalog.format_type(t.oid, NULL) AS "Name",
                               pg_catalog.obj_description(t.oid, 'pg_type') AS "Description"
                        FROM pg_catalog.pg_type t JOIN pg_catalog.pg_namespace n ON n.oid = t.typnamespace
                        WHERE (t.typrelid = 0 OR (SELECT c.relkind = 'c' FROM pg_catalog.pg_class c WHERE c.oid = t.typrelid))
                          AND NOT EXISTS (SELECT 1 FROM pg_catalog.pg_type el WHERE el.oid = t.typelem AND el.typarray = t.oid)
                          AND n.nspname <> 'pg_catalog' AND n.nspname <> 'information_schema'
                          AND (%s::text IS NULL OR t.typname ~ %s::text) ORDER BY 1, 2""", (name, name), title='List of data types')

    def cmd_dp(self, rest):
        schema, name = self.pattern(rest)
        self.catalog("""SELECT n.nspname AS "Schema", c.relname AS "Name",
                          CASE c.relkind WHEN 'r' THEN 'table' WHEN 'v' THEN 'view' WHEN 'm' THEN 'materialized view' WHEN 'S' THEN 'sequence'
                               WHEN 'f' THEN 'foreign table' WHEN 'p' THEN 'partitioned table' END AS "Type",
                          pg_catalog.array_to_string(c.relacl, E'\\n') AS "Access privileges"
                        FROM pg_catalog.pg_class c JOIN pg_catalog.pg_namespace n ON n.oid = c.relnamespace
                        WHERE c.relkind IN ('r','v','m','S','f','p') AND n.nspname !~ '^pg_' AND n.nspname <> 'information_schema'
                          AND (%s::text IS NULL OR n.nspname ~ %s::text) AND (%s::text IS NULL OR c.relname ~ %s::text) ORDER BY 1, 2""",
                     (schema, schema, name, name), title='Access privileges')

    cmd_z = cmd_dp

    def cmd_sf(self, rest):
        row = self.c.execute('SELECT pg_catalog.pg_get_functiondef(%s::pg_catalog.regprocedure::oid)' if '(' in rest
                             else 'SELECT pg_catalog.pg_get_functiondef(%s::pg_catalog.regproc::oid)', (rest.strip(),)).fetchone()
        self.write(row[0] + '\n')

    def cmd_sv(self, rest):
        row = self.c.execute('SELECT pg_catalog.pg_get_viewdef(%s::pg_catalog.regclass::oid, true)', (rest.strip(),)).fetchone()
        self.write('CREATE OR REPLACE VIEW %s AS\n%s\n' % (rest.strip(), row[0]))

    # ----------------------------------------------------------------- \d NAME
    def describe(self, oid, detail):
        head = self.c.execute("""SELECT n.nspname, c.relname, c.relkind, c.relhasindex, c.relchecks > 0, c.relhastriggers,
                                        c.relispartition, pg_catalog.pg_get_expr(c.relpartbound, c.oid), c.relrowsecurity
                                 FROM pg_catalog.pg_class c JOIN pg_catalog.pg_namespace n ON n.oid = c.relnamespace WHERE c.oid = %s""",
                              (oid,)).fetchone()
        schema, name, kind = head[0], head[1], head[2]
        label = {'r': 'Table', 'v': 'View', 'm': 'Materialized view', 'i': 'Index', 'S': 'Sequence', 'f': 'Foreign table',
                 'p': 'Partitioned table', 'I': 'Partitioned index'}.get(kind, 'Relation')
        columns = self.c.execute("""SELECT a.attname, pg_catalog.format_type(a.atttypid, a.atttypmod),
                                           (SELECT c.collname FROM pg_catalog.pg_collation c, pg_catalog.pg_type t
                                             WHERE c.oid = a.attcollation AND t.oid = a.atttypid AND a.attcollation <> t.typcollation),
                                           a.attnotnull, pg_catalog.pg_get_expr(d.adbin, d.adrelid, true), a.attidentity, a.attgenerated
                                    FROM pg_catalog.pg_attribute a LEFT JOIN pg_catalog.pg_attrdef d ON d.adrelid = a.attrelid AND d.adnum = a.attnum
                                    WHERE a.attrelid = %s AND a.attnum > 0 AND NOT a.attisdropped ORDER BY a.attnum""", (oid,)).fetchall()
        rows = []
        for attname, typ, collation, notnull, default, identity, generated in columns:
            if identity:
                default = 'generated %s as identity' % ('always' if identity == 'a' else 'by default')
            elif generated:
                default = 'generated always as (%s) stored' % default
            rows.append([attname, typ, collation or '', 'not null' if notnull else '', default or ''])
        names = ['Column', 'Type', 'Collation', 'Nullable', 'Default']
        table = _copy_settings(self.settings)
        table.footer = False
        self.write(format_result(names, [0] * 5, rows, table, title='%s "%s.%s"' % (label, schema, name)))
        if head[6]:
            self.write('Partition of: %s\n' % self.c.execute('SELECT inhparent::pg_catalog.regclass::text FROM pg_catalog.pg_inherits WHERE inhrelid = %s', (oid,)).fetchone()[0])
        for text in self._index_lines(oid):
            self.write(text)
        for title, query in (('Check constraints', """SELECT conname, pg_catalog.pg_get_constraintdef(oid, true) FROM pg_catalog.pg_constraint
                                                       WHERE conrelid = %s AND contype = 'c' ORDER BY 1"""),
                             ('Foreign-key constraints', """SELECT conname, pg_catalog.pg_get_constraintdef(oid, true) FROM pg_catalog.pg_constraint
                                                             WHERE conrelid = %s AND contype = 'f' ORDER BY 1"""),
                             ('Referenced by', """SELECT conrelid::pg_catalog.regclass::text, conname, pg_catalog.pg_get_constraintdef(oid, true)
                                                  FROM pg_catalog.pg_constraint WHERE confrelid = %s AND contype = 'f' ORDER BY 1, 2"""),
                             ('Triggers', """SELECT tgname, pg_catalog.pg_get_triggerdef(oid, true) FROM pg_catalog.pg_trigger
                                              WHERE tgrelid = %s AND NOT tgisinternal ORDER BY 1""")):
            found = self.c.execute(query, (oid,)).fetchall()
            if found:
                self.write('%s:\n' % title)
                for row in found:
                    if title == 'Referenced by':
                        self.write('    TABLE "%s" CONSTRAINT "%s" %s\n' % row)
                    elif title == 'Triggers':
                        self.write('    %s\n' % row[1])
                    else:
                        self.write('    "%s" %s\n' % row)
        if kind in ('v', 'm') and detail:
            self.write('View definition:\n%s\n' % self.c.execute('SELECT pg_catalog.pg_get_viewdef(%s, true)', (oid,)).fetchone()[0])

    def _index_lines(self, oid):
        rows = self.c.execute("""SELECT c2.relname, i.indisprimary, i.indisunique, pg_catalog.pg_get_indexdef(i.indexrelid, 0, true),
                                        pg_catalog.pg_get_constraintdef(con.oid, true), i.indisvalid
                                 FROM pg_catalog.pg_index i JOIN pg_catalog.pg_class c2 ON c2.oid = i.indexrelid
                                 LEFT JOIN pg_catalog.pg_constraint con ON con.conindid = i.indexrelid AND con.contype IN ('p','u','x')
                                 WHERE i.indrelid = %s ORDER BY i.indisprimary DESC, c2.relname""", (oid,)).fetchall()
        if not rows:
            return []
        lines = ['Indexes:\n']
        for name, primary, unique, definition, constraint, valid in rows:
            using = re.search(r'USING (\w+) (\(.*)$', definition)
            method, columns = (using.group(1), using.group(2)) if using else ('', '')
            tags = 'PRIMARY KEY, ' if primary else ('UNIQUE, ' if unique and not constraint else '')
            if constraint and not primary:
                tags = 'UNIQUE CONSTRAINT, ' if constraint.startswith('UNIQUE') else ''
            predicate = re.search(r' WHERE (.*)$', definition)
            lines.append('    "%s" %s%s %s%s%s\n' % (name, tags, method, columns.split(' WHERE ')[0],
                                                   ', predicate (%s)' % predicate.group(1) if predicate else '', '' if valid else ' INVALID'))
        return lines


def _copy_settings(settings):
    clone = Settings()
    clone.__dict__.update(settings.__dict__)
    return clone


# ---------------------------------------------------------------------------------------------------------
# entry point
# ---------------------------------------------------------------------------------------------------------
def main(argv=None, stdin=None, stdout=None):
    """``pg_native_psql.py CONNECTION_STRING``: a terminal session. The password comes from ``PGPASSWORD``."""
    import psycopg
    from psycopg.conninfo import conninfo_to_dict, make_conninfo
    argv = list(sys.argv[1:] if argv is None else argv)
    out = stdout or sys.stdout
    if not argv:
        print('usage: pg_native_psql.py CONNECTION_STRING', file=sys.stderr)
        return 2
    base = conninfo_to_dict(argv[0])
    if os.environ.get('PGPASSWORD') and 'password' not in base:
        base['password'] = os.environ['PGPASSWORD']
    interactive = stdin is None and sys.stdin.isatty()
    try:
        connection = psycopg.connect(make_conninfo(**base), autocommit=True)
    except Exception as error:      # noqa: BLE001
        print('connection failed: %s' % str(error).strip(), file=sys.stderr)
        return 2

    def connect(dbname, user=None):
        values = dict(base, dbname=dbname)
        if user:
            values['user'] = user
        return psycopg.connect(make_conninfo(**values), autocommit=True)

    if stdin is None:
        try:
            import readline      # noqa: F401 - line editing and history for input()
            history = os.environ.get('PSQL_HISTORY')
            if history and os.path.exists(history):
                readline.read_history_file(history)
        except ImportError:
            history = None
        reader = input
    else:
        history = None

        def reader(prompt):
            line = stdin.readline()
            if line == '':
                raise EOFError
            return line.rstrip('\n')
    shell = Shell(connection, reader=reader, out=out, local_files=os.environ.get('CDEADMIN_PSQL_LOCAL_FILES') == '1',
                  connect=connect, interactive=interactive)
    try:
        return shell.run()
    finally:
        try:
            if history and stdin is None:
                import readline
                readline.write_history_file(history)
        except Exception:      # noqa: BLE001
            pass
        try:
            shell.c.close()
        except Exception:      # noqa: BLE001
            pass


if __name__ == '__main__':
    sys.exit(main())
