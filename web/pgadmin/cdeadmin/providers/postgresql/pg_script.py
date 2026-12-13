"""Run a plain-format PostgreSQL dump script natively (UT-04): what ``psql -f`` did for ``pg_dump -Fp`` output.

Scope is the script a dump produces: SQL statements, ``COPY ... FROM stdin`` blocks with their inline data
(ended by ``\\.``), comments, dollar quoting, and the ``\\restrict`` / ``\\unrestrict`` guard lines newer
dumps carry.  Any other backslash command is refused by name; this is not an interactive shell.
"""
import re

COPY_STDIN = re.compile(r'^\s*COPY\s.+\sFROM\s+stdin\b', re.IGNORECASE | re.DOTALL)
ALLOWED_META = ('\\restrict', '\\unrestrict')


class ScriptError(RuntimeError):
    """The script holds something this runner does not execute."""


def iter_script(text):
    """Yield ``('sql', statement)`` and ``('copy', statement, data_bytes)`` in script order."""
    length = len(text)
    index = 0
    start = 0
    buffer_start = None
    while index < length:
        char = text[index]
        if buffer_start is None:
            # between statements: skip blanks, comments and allowed meta lines
            if char in ' \t\r\n':
                index += 1
                continue
            if text.startswith('--', index):
                index = _line_end(text, index)
                continue
            if text.startswith('/*', index):
                index = _block_end(text, index)
                continue
            if char == '\\':
                end = _line_end(text, index)
                command = text[index:end].split()[0]
                if command not in ALLOWED_META:
                    raise ScriptError('The script uses the psql command %s, which the native runner does not execute' % command)
                index = end
                continue
            buffer_start = index
            start = index
        if char == "'":
            escape = index > 0 and text[index - 1] in 'eE' and (index < 2 or not (text[index - 2].isalnum() or text[index - 2] == '_'))
            index = _quoted(text, index, "'", escape)
        elif char == '"':
            index = _quoted(text, index, '"', False)
        elif char == '$':
            match = re.match(r'\$([A-Za-z_\u0080-￿][\w\u0080-￿]*)?\$', text[index:index + 80])
            if match:
                tag = match.group(0)
                end = text.find(tag, index + len(tag))
                if end < 0:
                    raise ScriptError('Unterminated dollar-quoted string')
                index = end + len(tag)
            else:
                index += 1
        elif text.startswith('--', index):
            index = _line_end(text, index)
        elif text.startswith('/*', index):
            index = _block_end(text, index)
        elif char == ';':
            statement = text[start:index + 1]
            index += 1
            buffer_start = None
            if COPY_STDIN.match(statement):
                data, index = _copy_data(text, index)
                yield ('copy', statement, data)
            else:
                yield ('sql', statement)
        else:
            index += 1
    if buffer_start is not None and text[start:].strip():
        raise ScriptError('The script ends inside a statement')


def _line_end(text, index):
    end = text.find('\n', index)
    return len(text) if end < 0 else end + 1


def _block_end(text, index):
    depth = 0
    length = len(text)
    while index < length:
        if text.startswith('/*', index):
            depth += 1
            index += 2
        elif text.startswith('*/', index):
            depth -= 1
            index += 2
            if depth == 0:
                return index
        else:
            index += 1
    raise ScriptError('Unterminated block comment')


def _quoted(text, index, quote, backslash):
    index += 1
    length = len(text)
    while index < length:
        char = text[index]
        if backslash and char == '\\':
            index += 2
            continue
        if char == quote:
            if text.startswith(quote, index + 1):
                index += 2
                continue
            return index + 1
        index += 1
    raise ScriptError('Unterminated quoted text')


def _copy_data(text, index):
    """Return (bytes of the COPY data, index after the terminator line)."""
    newline = text.find('\n', index)
    if newline < 0:
        raise ScriptError('COPY data is missing')
    position = newline + 1
    begin = position
    length = len(text)
    while position < length:
        end = text.find('\n', position)
        line_end = length if end < 0 else end
        if text[position:line_end].rstrip('\r') == '\\.':
            data = text[begin:position]
            return data.encode('utf8'), (length if end < 0 else end + 1)
        position = line_end + 1
    raise ScriptError('COPY data is not terminated by a line holding \\.')


def run_script(connection, text, *, single_transaction=False, continue_on_error=False):
    """Execute a dump script; returns ``{'statements': n, 'copies': n, 'errors': [...]}``."""
    report = {'statements': 0, 'copies': 0, 'errors': []}
    connection.autocommit = not single_transaction
    with connection.cursor() as cursor:
        for item in iter_script(text):
            try:
                if item[0] == 'sql':
                    cursor.execute(item[1])
                    report['statements'] += 1
                else:
                    with cursor.copy(re.sub(r'\bstdin\b', 'STDIN', item[1].rstrip().rstrip(';'), count=1, flags=re.IGNORECASE)) as copy:
                        if item[2]:
                            copy.write(item[2])
                    report['copies'] += 1
            except Exception as error:      # noqa: BLE001 - reported with the statement
                if single_transaction or not continue_on_error:
                    if single_transaction:
                        connection.rollback()
                    raise ScriptError('Statement failed: %s: %s' % (item[1].strip().splitlines()[0][:120], error)) from error
                report['errors'].append({'statement': item[1].strip().splitlines()[0][:120], 'error': str(error)})
                try:
                    connection.rollback()
                except Exception:
                    pass
        if single_transaction:
            connection.commit()
    return report
