##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################
"""SQL read by PostgreSQL's own parser, as a tree of Python objects, and written from such a tree again.

The parser is libpg_query (BSD-3-Clause), built into one library by ``tools/development/postgresql_parser.py``; ``sql_schema.json``, made from it, says
which nodes, fields and values there are.

    statements = parse_sql('SELECT 1')          a tuple of RawStmt
    statements[0].stmt                          ast.SelectStmt, with the fields that the node has in PostgreSQL
    write(statements[0].stmt.targetList[0].val)     '1'

A node reads its fields when they are asked for. A field that the statement does not set is None, False or 0; a list that is not there is None. A name that the
node does not have is an AttributeError, so a check that asks for a wrong name cannot pass by accident. Positions of single nodes are left out: the parser counts
them in bytes, and nothing here needs them."""

from __future__ import annotations

import ctypes
import enum
import json
import re
import struct
import threading
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Iterator, Optional

HERE = Path(__file__).parent
VERSION = 1                                           # of studio_sql.c
POSTGRESQL = '18.6'
NO_BACKSLASH_QUOTE, PLAIN_STRINGS_OFF, NO_ESCAPE_WARNING = 16, 32, 64           # the options of a session that change how text is read
_lock = threading.Lock()
_state: dict[str, ctypes.CDLL] = {}


class ParserMissing(RuntimeError):
    """This installation has no PostgreSQL parser, or one of another version."""


class ParseError(ValueError):
    """PostgreSQL does not accept the text. ``position`` counts characters from 0 and is None when the parser does not say where."""

    def __init__(self, message: str, position: Optional[int] = None):
        super().__init__(message, position)
        self.message, self.position = message, position

    def __str__(self) -> str:
        return self.message if self.position is None else '%s, at character %d' % (self.message, self.position + 1)


class _Answer(ctypes.Structure):
    _fields_ = [('data', ctypes.c_void_p), ('length', ctypes.c_uint64), ('error', ctypes.c_char_p), ('position', ctypes.c_int32)]


def library() -> ctypes.CDLL:
    with _lock:
        if 'library' not in _state:
            _state['library'] = _load()
        return _state['library']


def _load() -> ctypes.CDLL:
    for path in sorted((HERE / 'native').glob('studio_postgresql_parser.*')):
        if path.suffix not in ('.so', '.dll', '.dylib'):
            continue
        try:
            found = ctypes.CDLL(str(path))
            found.studio_sql_version.restype, found.studio_sql_postgresql.restype = ctypes.c_int32, ctypes.c_char_p
            if found.studio_sql_version() != VERSION or found.studio_sql_postgresql() != POSTGRESQL.encode():
                continue
        except (OSError, AttributeError):                       # built for another system, or an older one
            continue
        for name, given in (('parse', [ctypes.c_char_p, ctypes.c_int32]), ('parse_json', [ctypes.c_char_p, ctypes.c_int32]),
                            ('parse_plpgsql', [ctypes.c_char_p, ctypes.c_int32, ctypes.c_int32]), ('write', [ctypes.c_char_p, ctypes.c_uint64])):
            call = getattr(found, 'studio_sql_' + name)
            call.argtypes, call.restype = given, ctypes.POINTER(_Answer)
        found.studio_sql_release.argtypes, found.studio_sql_release.restype = [ctypes.POINTER(_Answer)], None
        return found
    raise ParserMissing('The PostgreSQL parser is not in this installation. Build it with tools/development/postgresql_parser.py.')


def _ask(name: str, *given: Any) -> bytes:
    found = library()
    answer = getattr(found, 'studio_sql_' + name)(*given)
    if not answer:
        raise MemoryError('The PostgreSQL parser gave no answer')
    try:
        if answer.contents.error is not None:
            position = answer.contents.position
            raise ParseError(answer.contents.error.decode('utf-8', 'replace'), position - 1 if position > 0 else None)
        return ctypes.string_at(answer.contents.data, answer.contents.length)
    finally:
        found.studio_sql_release(answer)


def _bytes(text: str) -> bytes:
    """The text for the parser. The C code stops at a NUL and would pass the part before it, so such a text is refused."""
    if '\x00' in text:
        raise ParseError('SQL text cannot contain a NUL character', text.index('\x00'))
    try:
        return text.encode('utf-8')
    except UnicodeEncodeError as error:
        raise ParseError('SQL text contains a character that is not valid', error.start) from None


def parse_json(text: str, options: int = 0) -> dict[str, Any]:
    """The tree as the parser writes it in JSON. Its positions count bytes."""
    found = _ask('parse_json', _bytes(text), options)
    try:
        return json.loads(found)
    except RecursionError:
        raise ParseError('The statement is nested too deeply') from None
    except ValueError:                                          # a string in the statement whose escapes do not make valid text
        raise ParseError('The statement contains a string that is not valid text') from None


def check_plpgsql(text: str, options: int = 0, body_options: int = 0) -> None:
    """Reads the PL/pgSQL body of a CREATE FUNCTION, CREATE PROCEDURE or DO statement; ParseError when PostgreSQL does not accept it."""
    _ask('parse_plpgsql', _bytes(text), options, body_options)


# -- the nodes ----------------------------------------------------------------

_schema = json.loads((HERE / 'sql_schema.json').read_text(encoding='utf-8'))
_words: dict[str, tuple[dict[int, enum.IntEnum], dict[int, int]]] = {}             # number in the message -> value, and the value's number back
enums = SimpleNamespace()
for _name, _rows in _schema['words'].items():
    _made = enum.IntEnum(_name, {word: value for word, (value, _at) in _rows.items()})       # type: ignore[misc]
    setattr(enums, _name, _made)
    _words[_name] = {at: _made[word] for word, (_value, at) in _rows.items()}, {int(_made[word]): at for word, (_value, at) in _rows.items()}


def _number(data: bytes, at: int) -> tuple[int, int]:
    value = shift = 0
    while True:
        byte = data[at]
        value |= (byte & 127) << shift
        at += 1
        if byte < 128:
            return value, at
        shift += 7


def _packed(value: int) -> bytes:
    value &= (1 << 64) - 1
    made = bytearray()
    while value > 127:
        made.append(value & 127 | 128)
        value >>= 7
    made.append(value)
    return bytes(made)


def _block(number: int, data: bytes) -> bytes:
    return _packed(number << 3 | 2) + _packed(len(data)) + data


def _parts(data: bytes) -> Iterator[tuple[int, int, Any, int, int]]:
    """The fields of one message: number, kind, value, and where it begins and ends."""
    at, size = 0, len(data)
    while at < size:
        begin = at
        key, at = _number(data, at)
        kind = key & 7
        value: Any
        if kind == 0:
            value, at = _number(data, at)
        elif kind == 2:
            length, at = _number(data, at)
            value, at = data[at:at + length], at + length
        elif kind == 1:
            value, at = data[at:at + 8], at + 8
        else:
            raise ParseError('The tree of the statement is damaged')
        yield key >> 3, kind, value, begin, at


class Node:
    """One node of the tree. It does not change; ``changed`` makes another one."""

    __slots__ = ('_data', '_values')
    _fields: dict[str, tuple[int, str, bool]] = {}              # name -> number, kind, many
    _numbers: dict[int, str] = {}
    _names: tuple[str, ...] = ()

    def __init__(self, data: bytes = b''):
        self._data, self._values = data, None

    def __iter__(self) -> Iterator[str]:
        return iter(self._names)

    def __getattr__(self, name: str) -> Any:
        if name.startswith('_') or name not in self._names:
            raise AttributeError('%s has no field %r' % (type(self).__name__, name))
        if self._values is None:
            self._values = self._read()
        return self._values[name]

    def _read(self) -> dict[str, Any]:
        found: dict[str, Any] = {name: [] if many else {'b': False, 'i': 0, 'd': 0.0}.get(kind) for name, (_at, kind, many) in self._fields.items()}
        for number, _kind, value, _begin, _end in _parts(self._data):
            name = self._numbers.get(number)
            if name is None:
                raise ParseError('The tree of the statement has a field that is not known')
            _at, kind, many = self._fields[name]
            if many:
                found[name].append(_value(kind, value))
            else:
                found[name] = _value(kind, value)
        for name, (_at, _kind, many) in self._fields.items():
            if many:
                found[name] = tuple(found[name]) or None
        if 'sval' in found and found['sval'] is None:           # an empty string is not sent; in a String it is the value itself
            found['sval'] = ''
        return found

    def changed(self, **fields: Any) -> 'Node':
        """The same node with other values in the fields that are named; the values are nodes, tuples of nodes or None."""
        taken = {self._fields[name][0] for name in fields}
        made = bytearray(b''.join(self._data[begin:end] for number, _kind, _value, begin, end in _parts(self._data) if number not in taken))
        for name, value in fields.items():
            number, kind, many = self._fields[name]
            for one in (value if many else (value,)) or ():
                if one is not None or many:
                    made += _block(number, _wrap(one) if kind == 'Node' else one._data)
        return type(self)(bytes(made))

    def __eq__(self, other: object) -> bool:
        if type(self) is not type(other):
            return NotImplemented if not isinstance(other, Node) else False
        return self._data == other._data or all(getattr(self, name) == getattr(other, name) for name in self._names)                       # type: ignore[attr-defined]

    __hash__ = None                                             # type: ignore[assignment]

    def __repr__(self) -> str:
        return '%s(%s)' % (type(self).__name__, ', '.join('%s=%r' % (name, value) for name in self._names if (value := getattr(self, name)) not in (None, False)))


class _Constant(Node):
    """A_Const: ``val`` is the node with the value, or None for NULL."""

    __slots__ = ()

    def _read(self) -> dict[str, Any]:
        found = super()._read()
        found['sval'] = found['sval'] or None
        return {'val': next((found[name] for name in ('ival', 'fval', 'boolval', 'sval', 'bsval') if found[name] is not None), None), 'isnull': found['isnull']}


ast = SimpleNamespace()
for _name, _fields in _schema['nodes'].items():
    _known = {name: (at, kind, many) for name, at, kind, many in _fields}
    _shown = tuple(name for name, (_at, _kind, _many) in _known.items() if _kind != 'i' or _name == 'RawStmt' or not name.endswith(('location', 'list_start', 'list_end')))
    setattr(ast, _name, type(_name, (_Constant if _name == 'A_Const' else Node,), {
        '__slots__': (), '__module__': __name__, '_fields': _known, '_numbers': {at: name for name, (at, _kind, _many) in _known.items()},
        '_names': ('isnull', 'val') if _name == 'A_Const' else _shown}))
_wrapped = {number: getattr(ast, name) for name, number in _schema['wrapped'].items() if hasattr(ast, name)}
_places = {kind: number for number, kind in _wrapped.items()}


def _value(kind: str, value: Any) -> Any:
    if kind == 'Node':
        return _unwrap(value)
    if kind == 's':
        try:
            return value.decode('utf-8')
        except UnicodeDecodeError:
            raise ParseError('The statement contains a string that is not valid text') from None
    if kind == 'i':
        return value - (1 << 64) if value >> 63 else value
    if kind == 'b':
        return bool(value)
    if kind == 'd':
        return struct.unpack('<d', value)[0]
    if kind in _words:
        return _words[kind][0].get(value)
    return getattr(ast, kind)(value)


def _unwrap(data: bytes) -> Any:
    """The node inside the general message that can hold any of them. A list is a tuple, and an empty message is None."""
    for number, _kind, value, _begin, _end in _parts(data):
        kind = _wrapped.get(number)
        if kind is None:
            raise ParseError('The tree of the statement has a node that is not known')
        return (kind(value).items or ()) if kind is ast.List else kind(value)
    return None


def _wrap(node: Any) -> bytes:
    if node is None:
        return b''
    if isinstance(node, tuple):
        return _block(_places[ast.List], b''.join(_block(1, _wrap(one)) for one in node))
    return _block(_places[type(node)], node._data)


def parse_sql(text: str, options: int = 0) -> tuple[Any, ...]:
    """The statements of the text, each as a RawStmt. ``stmt_location`` and ``stmt_len`` count bytes, as the parser does."""
    return ast.ParseResult(_ask('parse', _bytes(text), options)).stmts or ()


def spans(text: str, tree: dict[str, Any]) -> list[slice]:
    """Where each statement of ``parse_json`` stands in the text, in characters, without the space around it."""
    raw, found = text.encode('utf-8'), []
    at = shown = 0                                              # the same place in bytes and in characters
    for statement in tree.get('stmts', []):
        begin = statement.get('stmt_location', 0)
        end = begin + statement['stmt_len'] if statement.get('stmt_len') else len(raw)
        shown, at = shown + len(raw[at:begin].decode('utf-8')), begin
        part = raw[begin:end].decode('utf-8')
        found.append(slice(shown + len(part) - len(part.lstrip()), shown + len(part.rstrip())))
    return found


# -- writing ------------------------------------------------------------------

def _written(statement: Any) -> str:
    data = _block(2, _block(1, _wrap(statement)))                                          # ParseResult.stmts, RawStmt.stmt
    return _ask('write', data, len(data)).decode('utf-8')


def write(node: Any) -> str:
    """The SQL text of a statement, an expression or the name of a type, in the words of PostgreSQL's parser. A list is written with commas."""
    if isinstance(node, tuple):
        return ', '.join(write(one) for one in node)
    if isinstance(node, ast.RawStmt):
        node = node.stmt
    if not isinstance(node, Node):
        raise TypeError('Only a node of a statement can be written')
    if type(node) not in _places:
        raise TypeError('%s cannot be written by itself' % type(node).__name__)
    if type(node).__name__.endswith('Stmt'):
        return _written(node)
    if isinstance(node, ast.TypeName):
        open_ended = [getattr(one, 'sval', None) for one in node.names or ()] == ['pg_catalog', 'bpchar'] and not node.typmods
        begin = 'CREATE FUNCTION f() RETURNS '
        text = _written(_envelopes['type'].changed(returnType=node))
    else:
        begin, select = 'SELECT ', _envelopes['expression']
        text = _written(select.changed(targetList=(select.targetList[0].changed(val=node),)))
    if not text.startswith(begin) or len(text) == len(begin):
        raise ValueError('This part of a statement cannot be written by itself')
    text = text[len(begin):]
    if isinstance(node, ast.TypeName):                          # the names that PostgreSQL itself shows, where the library has others
        for pattern, shown in (r'(SETOF )?int(?=$|\[)', r'\g<1>integer'), (r'(SETOF )?pg_catalog\.varbit(?=$|[(\[])', r'\g<1>bit varying'), (r'(SETOF )?(time|timestamp) \(', r'\g<1>\2('):
            text = re.sub('^' + pattern, lambda found: found.expand(shown.replace(r'\g<1>', found[1] or '')), text)
        if open_ended:                                          # "char" alone means one character; this type has no length
            text = re.sub(r'^(SETOF )?(pg_catalog\.)?(char|bpchar)\b', lambda found: (found[1] or '') + 'bpchar', text)
    return text


def without(node: Any, test: Any) -> Any:
    """The tree with every node for which ``test`` gives another node replaced by that one."""
    try:
        return _without(node, test)
    except RecursionError:
        raise ParseError('The statement is nested too deeply') from None


def _without(node: Any, test: Any) -> Any:
    if isinstance(node, tuple):
        made = tuple(_without(one, test) for one in node)
        return node if all(one is other for one, other in zip(node, made)) else made
    if not isinstance(node, Node):
        return node
    other = test(node)
    if other is not None:
        return other
    changes = {}
    for name, (_at, kind, _many) in node._fields.items():
        if kind in ('b', 'i', 's', 'd') or kind in _words or isinstance(node, _Constant):
            continue
        before = getattr(node, name)
        after = _without(before, test)
        if after is not before:
            changes[name] = after
    return node.changed(**changes) if changes else node


class _Envelopes(dict):                                       # type: ignore[type-arg]
    """SELECT statements that an expression or a type is put into, read by the parser itself when they are first needed."""

    def __missing__(self, name: str) -> Any:
        self[name] = parse_sql({'expression': 'SELECT NULL', 'type': 'CREATE FUNCTION f() RETURNS int'}[name])[0].stmt
        return self[name]


_envelopes = _Envelopes()
