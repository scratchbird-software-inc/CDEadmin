##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""The short form of SBN, which people write by hand, as the long form that :mod:`parse` reads (``standard/language``, mainly chapter 09 and the grammar).

``expanded(text)`` returns the same document with every element, relation, dataset and view declared on its own, each property under its full name and each name in
quotes. A text that is in the long form already is returned as it is, after a few searches over it (:func:`is_short`). The result is for reading; it is never saved.

The work is done in two steps, because a name may be used before it is declared: ``_File`` reads the statements (``_read``), then follows the references, applies
templates and defaults (``settle``) and writes the long form (``written``). What a picture does not need (documents, sources, assets, style sheets, bindings, the
settings of the work area other than its theme and defaults) is passed over. A mistake in the text is a ``DDNParseError`` that begins with its line number.
"""

from __future__ import annotations

import copy
import datetime
import enum
import posixpath
import re
import unicodedata
from dataclasses import dataclass, field
from typing import Any, Mapping, Sequence

from .parse import LONG_EDGE, DDNParseError, long_text_at, long_text_close, long_text_lines

LINE_BREAK = '\u2028'                       # a line break inside a text a card draws (the card and table chapters)
RECIPES = {'erd': ('sbn@1', 'entity', 'assoc'), 'mindmap': ('mindmap.basic@1', 'object', 'assoc'), 'bar': ('chart.basic@1', None, None)}    # profile, element, relation
ALIASES = {'sbn::' + word: word for word in RECIPES}
ERD_COLUMNS = ('field', 'type', 'domain', 'key', 'comment')                      # how a bare field row is read when the view gives no header
COLUMN_TYPES = ('text', 'number', 'integer', 'boolean', 'date', 'timestamp', 'reference', 'json')
SHORT_KEYS = {'look': ['style', 'look'], 'font': ['style', 'font'], 'font-size': ['style', 'font_size'], 'design.state': ['status']}     # the reader calls the state status
PLACEHOLDERS = {'entity': '<table>', 'table': '<table>', 'mindmap': '<topic>'}
# The properties that belong to one appearance and not to a definition (the property codex): the reader looks for them in the view.
APPEARANCE = frozenset(('aspect_ratio', 'body', 'border', 'columns', 'include_in_output', 'label', 'layer', 'legend', 'locked', 'marks', 'max_size', 'min_size', 'note',
                        'opacity', 'order', 'padding', 'parent', 'pinned', 'position', 'rotation', 'route', 'section_order', 'sections', 'size', 'visible'))
NOT_DEFAULTS = ('id', 'name', 'title', 'status', 'acceptance', 'data', 'source')  # facts, which no default supplies
STATEMENTS = ('version', 'include', 'style', 'workarea', 'defaults', 'view', 'document', 'element', 'data', 'source', 'notes', 'asset', 'template', 'connect', 'relation',
              'bind', 'selection', *RECIPES)


class _Nothing(enum.Enum):                  # members of an enumeration stay themselves when a record is copied
    BARE = 1                                # a property written with no value
    MISSING = 2                             # a template parameter nobody gave a value


BARE, MISSING = _Nothing.BARE, _Nothing.MISSING

# -- is a text in the short form ------------------------------------------------------------------------------------------------------------------------------

_Q = r'"(?:[^"\n]|"")*"'
_ONE = r'(?:' + _Q + r'|(?:[^\s"\':]|::(?!"))+)'                                   # a name the long form can hold: quoted, or one word
_REF = r'(?:' + _Q + r'(?:::(?:' + _Q + r'|[^\s"\':]+))?|(?:[^\s"\':]|::(?!"))+)'
_END = r'[ \t\r]*$'
_TOP = re.compile(r'^(?![\s/]|$|\Z|version |include [^\'\s]|style |workarea |(?:element|relation|view|selection|data|source) ' + _ONE + r' as (?!"?sbn::)' + _ONE + _END
                  + r'|(?:data|selection) ' + _ONE + _END + r')', re.M)
_LINE = re.compile(r'^[ \t]++(?:[\w.-]++ ++\'|use (?!' + _REF + r'(?: named ' + _ONE + r')?' + _END + r')|endpoint (?!' + _REF + r'(?: at ' + _ONE + r')?' + _END + r')'
                   r'|(?:title|name|description) +(?!")\S+ +\S)', re.M)
_KEY = re.compile(r'^( ++)(?:(?:look|font|font-size)(?= )|[a-z_-]++(?:\.[a-z_-]++)++(?= ))', re.M)
_CHILD = (r'^(?:%s(?!with' + _END + r'|use |endpoint |//|\s|$)|[a-z][^\n]*\n(?:[ \t]*(?://[^\n]*)?\n)*[ \t]+(?!with' + _END + r'|use |endpoint |//)\S)')
_INDENT = re.compile(r'^[a-z][^\n]*\n(?:[ \t]*(?://[^\n]*)?\n)*([ \t]+)\S', re.M)
_PROSE = re.compile(r'^([ \t]++)(?:description|draft\.text)[ \t\r]*\n(?:[ \t\r]*\n)*\1[ \t]+\S', re.M)      # a text written under its key
_COMPANION = re.compile(r'^version +"?sbn[an]_', re.M)


def is_short(text: str) -> bool:
    """Whether the text uses anything of the short form. The searches run over the text as it is; only one that looks suspicious is read line by line."""
    plain = text
    if '"""' in text:                                                              # what stands inside a long text is not notation
        lines = text.split('\n')
        plain = '\n'.join('' if inside else line for line, inside in zip(lines, long_text_lines(lines)))
    if _COMPANION.search(plain):                                                   # an animation or a file of texts holds no diagram
        return False
    if _TOP.search(plain) or _LINE.search(plain) or _PROSE.search(plain):
        return True
    for found in _KEY.finditer(plain):                                             # a short or dotted key stands directly in a ``with`` block
        at, depth = found.start(), len(found.group(1))
        while at > 0:
            start = plain.rfind('\n', 0, at - 1) + 1
            line = plain[start:at - 1]
            if line.strip() and not line.lstrip().startswith('//') and len(line) - len(line.lstrip(' ')) < depth:
                if line.strip() == 'with':
                    return True
                break
            at = start
    widths = {found.group(1) for found in _INDENT.finditer(plain)}                 # how far the statements under a declaration are indented: in most files, one width
    if any(re.search(_CHILD % width, plain, re.M) for width in widths):
        return any(child.word not in ('with', 'use', 'endpoint') for block in _Lines(text).blocks() for child in block.children())
    return False


def expanded(text: str) -> str:
    """The document in the long form; the same text when it is in that form already."""
    return _File(text).written() if is_short(text) else text


class Files:
    """The files of a workspace in the long form, each read when it is asked for. A file with a mistake is left as it is and told of in ``faults``."""

    def __init__(self, files: Mapping[str, str], entry: str) -> None:
        self.files, self.entry = files, entry
        self.faults: list[dict[str, Any]] = []
        self.failed: set[str] = set()
        self._read: dict[str, '_File | None'] = {}
        self._written: dict[str, str] = {}

    def __contains__(self, name: str) -> bool:
        return name in self.files

    def _fault(self, name: str, error: DDNParseError) -> None:
        self.failed.add(name)
        self.faults.append({'code': 'SBN-TEXT', 'severity': 'error', 'message': str(error) if name == self.entry else '%s, %s' % (name, error), 'target': None})

    def read(self, name: str) -> '_File | None':
        """What a file declares, for the files that use it; None when it cannot be read."""
        if name not in self._read:
            self._read[name] = None                                    # for a file that is asked for again while it is being read
            try:
                file = self._read[name] = _File(str(self.files[name]), name, self)
                file.settle()
            except DDNParseError as error:
                self._read[name] = None
                self._fault(name, error)
        return self._read[name]

    def __getitem__(self, name: str) -> str:
        if name not in self._written:
            text = self._written[name] = str(self.files[name])
            if is_short(text):
                try:
                    file = self.read(name)
                    self._written[name] = file.written() if file else text if name == self.entry else ''
                except DDNParseError as error:
                    self._fault(name, error)
                    self._written[name] = text if name == self.entry else ''
        return self._written[name]


# -- lines and blocks -----------------------------------------------------------------------------------------------------------------------------------------

_LITERAL = re.compile(r'(?:notes(?:[\s:]|$)|draft(?: +(?:fields|table))?$|fields$|data(?:\s|$))')      # statements whose body is text or rows, not statements
_WORD = re.compile(r'[a-z]+(?=[\s:]|$)')


def _fail(at: '_Block | int', message: str) -> Any:
    raise DDNParseError('line %d: %s' % ((at if isinstance(at, int) else at.at) + 1, message))


class _Lines:
    """The lines of a text with their indentation; lines inside a text in three quotes are marked and never read as statements."""

    def __init__(self, text: str) -> None:
        self.lines = text.lstrip('\ufeff').replace('\r\n', '\n').split('\n')
        self.indent = [len(line) - len(line.lstrip()) if line.strip() else -1 for line in self.lines]
        self.comment = [line.lstrip().startswith('//') for line in self.lines]
        self.inside = long_text_lines(self.lines) if '"""' in text else [False] * len(self.lines)

    def stop(self, at: int, end: int) -> int:
        """The line after the block that starts at ``at``: the next one that is not further in. A comment ends a literal block only."""
        literal = _LITERAL.match(self.lines[at].strip())
        for n in range(at + 1, end):
            if 0 <= self.indent[n] <= self.indent[at] and not self.inside[n] and (literal or not self.comment[n]):
                return n
        return end

    def blocks(self, start: int = 0, end: int | None = None) -> list['_Block']:
        end, found, level, n = len(self.lines) if end is None else end, [], None, start
        while n < end:
            if self.indent[n] < 0 or self.comment[n] or self.inside[n]:
                n += 1
                continue
            line = self.lines[n]
            if '\t' in line[:self.indent[n]]:
                _fail(n, 'this line is indented with a tab. Use spaces.')
            level = self.indent[n] if level is None else level
            if self.indent[n] != level:
                _fail(n, 'this line is indented by %d spaces, and the lines it belongs with by %d.' % (self.indent[n], level))
            found.append(_Block(self, n, self.stop(n, end), line.strip()))
            n = found[-1].end
        return found


@dataclass
class _Block:
    """A statement: its line and the lines that are indented under it."""
    source: _Lines
    at: int
    end: int
    text: str

    @property
    def word(self) -> str:
        found = _WORD.match(self.text)
        return found.group() if found else ''

    def children(self) -> list['_Block']:
        return self.source.blocks(self.at + 1, self.end)

    def raw(self) -> list[tuple[int, str]]:
        """The body as written, with line numbers, less the indentation of its first line and the blank lines around it."""
        body = [(n, self.source.lines[n].rstrip()) for n in range(self.at + 1, self.end)]
        while body and not body[-1][1]:
            body.pop()
        while body and not body[0][1]:
            body.pop(0)
        cut = len(body[0][1]) - len(body[0][1].lstrip()) if body else 0
        return [(n, line[min(cut, len(line) - len(line.lstrip())):]) for n, line in body]

    def rows(self) -> list[tuple[int, str]]:
        return [(n, line.strip()) for n, line in self.raw() if line.strip()]


# -- words, names and values ----------------------------------------------------------------------------------------------------------------------------------

_TOKEN = re.compile(r'\s*(?:"((?:[^"]|"")*)"|\'((?:[^\']|\'\')*)\'|(::)|(:)|([^\s:"\'][^\s:]*))')
_NUMBER = re.compile(r'[+-]?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?')
_MEASURE = re.compile(r'(\d+(?:\.\d+)?) *(pt|px)')
_BAR_ROW = re.compile(r'(.*\S)\s+(?:([+-]?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?)|"([^"]*)"|\'([^\']*)\')')


@dataclass
class _Token:
    kind: str                               # quoted, word, '::' or ':'
    value: str
    start: int
    end: int


def _tokens(text: str, at: _Block) -> list[_Token]:
    """The words of a header up to the colon that begins its title, which may hold any quotation marks."""
    out: list[_Token] = []
    n = 0
    while text[n:].strip() and not (out and out[-1].kind == ':'):
        found = _TOKEN.match(text, n)
        if found is None:
            _fail(at, 'a quotation mark is opened and not closed.')
        double, single, scope, colon, word = found.groups()
        kind = '::' if scope else ':' if colon else 'word' if word is not None else 'quoted'
        value = double.replace('""', '"') if double is not None else single.replace("''", "'") if single is not None else scope or colon or word
        out.append(_Token(kind, unicodedata.normalize('NFC', value), found.end() - len(found.group().lstrip()), found.end()))
        n = found.end()
    return out


def _clauses(text: str, at: _Block, words: Sequence[str]) -> tuple[list[list[_Token]], str | None]:
    """The parts of a header between its clause words, the first being what stands before them, and the title after the colon. A clause that is not there is empty."""
    parts: list[list[_Token]] = [[] for _ in range(len(words) + 1)]
    place = 0
    for token in _tokens(text, at):
        if token.kind == ':':
            title = text[token.end:].strip()
            return parts, _whole(title, at) if title else None
        following = next((n for n in range(place, len(words)) if token.kind == 'word' and token.value == words[n]), None)
        if following is None or not text[token.end:].strip():        # a word that nothing follows is part of the name
            parts[place].append(token)
        else:
            place = following + 1
    return parts, None


def _whole(text: str, at: '_Block | int') -> str:
    """A value that fills the rest of a line: in quotes, or as it stands."""
    text = text.strip()
    if text[:1] in ('"', "'"):
        quote, parts = text[0], re.fullmatch(r'"((?:[^"]|"")*)"' if text[0] == '"' else r"'((?:[^']|'')*)'", text)
        if parts is None:
            _fail(at, 'the quotation mark that opens this value is not closed at its end.')
        text = parts.group(1).replace(quote * 2, quote)
    return text


def _name(tokens: Sequence[_Token], at: _Block) -> str:
    if len(tokens) > 1 and any(t.kind != 'word' for t in tokens):
        _fail(at, 'a name with quotation marks or “::” inside it must be in quotes as a whole.')
    return ' '.join(t.value for t in tokens)


def _role(tokens: Sequence[_Token], at: _Block) -> str:
    extra = next((b for a, b in zip(tokens, tokens[1:]) if '::' not in (a.kind, b.kind)), None)
    if extra:
        _fail(at, 'a type is one word, and “%s” follows it.' % extra.value)
    return ''.join(t.value for t in tokens)


@dataclass
class _Ref:
    """A name as it is referred to, with the file that says it."""
    home: '_File'
    file: str | None
    name: str
    at: _Block


def _scalar(text: str, at: _Block) -> Any:
    if text[:1] in ('"', "'"):
        return _whole(text, at)
    if text in ('true', 'false'):
        return text == 'true'
    if text == 'null':
        return None
    if text in ('empty list', 'empty record'):
        return [] if text == 'empty list' else {}
    if _NUMBER.fullmatch(text):
        return float(text) if re.search('[.eE]', text) else int(text)
    return text


def _put(record: dict[str, Any], path: Sequence[str], value: Any, at: _Block) -> None:
    for key in path[:-1]:
        if record.get(key) is BARE:
            record[key] = {}
        record = record.setdefault(key, {})
        if not isinstance(record, dict):
            _fail(at, '“%s” has a value already, so nothing can be written inside it.' % key)
    key = path[-1]
    if isinstance(value, dict) and isinstance(record.get(key), dict):
        for name, inner in value.items():
            _put(record[key], [name], inner, at)
    elif key in record:
        _fail(at, '“%s” is written twice.' % '.'.join(path))
    else:
        record[key] = value


def _under(record: dict[str, Any], more: Mapping[str, Any]) -> dict[str, Any]:
    """Add what ``record`` does not say itself. Records are joined leaf by leaf; a list is one value."""
    for key, value in more.items():
        if key not in record:
            record[key] = copy.deepcopy(value)
        elif isinstance(record[key], dict) and isinstance(value, Mapping):
            _under(record[key], value)
    return record


def _without(record: Mapping[str, Any], said: Mapping[str, Any]) -> dict[str, Any]:
    """What is left of ``record`` when the leaves that ``said`` has are taken away."""
    out = {}
    for key, value in record.items():
        if key not in said:
            out[key] = value
        elif isinstance(value, Mapping) and isinstance(said[key], Mapping) and (rest := _without(value, said[key])):
            out[key] = rest
    return out


# -- tables ---------------------------------------------------------------------------------------------------------------------------------------------------

def _cells(text: str, line: int, inner: str = '') -> list[list[tuple[str | None, bool]]]:
    """The cells of a row, divided at the dots outside quotes, each divided again at ``inner``: pairs of the value (None when there is none) and whether it is quoted."""
    cells: list[list[tuple[str | None, bool]]] = [[]]
    n = 0
    while True:
        while text[n:n + 1].isspace():
            n += 1
        if text[n:n + 1] in ('"', "'"):
            quoted = re.compile(r'"((?:[^"]|"")*)"\s*' if text[n] == '"' else r"'((?:[^']|'')*)'\s*").match(text, n)
            if quoted is None:
                _fail(line, 'a quotation mark is opened and not closed.')
            cells[-1].append((quoted.group(1).replace(text[n] * 2, text[n]), True))
            n = quoted.end()
            if n < len(text) and text[n] not in '.' + inner:
                _fail(line, 'a dot must separate this quoted cell from what follows it.')
        else:
            start = n
            while n < len(text) and text[n] not in '.' + inner:
                n += 1
            cells[-1].append((text[start:n].strip() or None, False))
        if n >= len(text):
            return cells
        if text[n] == '.':
            cells.append([])
        n += 1


def _columns(text: str, line: int) -> list[dict[str, Any]]:
    """A header row: ``name:type:alignment:percentage:minchars:maxlines`` for each column; what is left out keeps its default."""
    columns = []
    for (name, _quoted), *settings in _cells(text, line, ':'):
        if name is None:
            _fail(line, 'a column of this header has no name.')
        column: dict[str, Any] = {'id': name, 'label': name}
        if settings and settings[0][0] in COLUMN_TYPES:
            column['type'] = settings.pop(0)[0]
        if len(settings) > 4:
            _fail(line, 'the column “%s” has more settings than alignment, percentage, minimum characters and maximum lines.' % name)
        for key, pattern, (value, _quoted) in zip(('alignment', 'percentage', 'min_chars', 'max_lines'), ('[rlcf][tmb]?', r'\d+(?:\.\d+)?', r'[1-9]\d*', r'[1-9]\d*'), settings):
            if value is not None:
                if not re.fullmatch(pattern, value):
                    _fail(line, '“%s” is not a %s for the column “%s”.' % (value, key.replace('_', ' '), name))
                column[key] = value if key == 'alignment' else float(value) if '.' in value else int(value)
        columns.append(column)
    return columns


def _typed(value: str | None, quoted: bool, column: Mapping[str, Any], line: int) -> Any:
    kind = column.get('type')
    if value is None or (kind and value == 'null' and not quoted):
        return None
    try:
        if kind in ('number', 'integer'):
            if not _NUMBER.fullmatch(value) or kind == 'integer' and not float(value).is_integer():
                raise ValueError
            return int(value) if re.fullmatch(r'[+-]?\d+', value) else float(value)
        if kind == 'boolean':
            return {'true': True, 'false': False}[value]
        if kind in ('date', 'timestamp'):
            (datetime.date if kind == 'date' else datetime.datetime).fromisoformat(value)
    except (ValueError, KeyError):
        _fail(line, '“%s” is not a %s, which the column “%s” asks for.' % (value, kind, column['label']))
    return value


def _row(text: str, line: int, columns: Sequence[Mapping[str, Any]]) -> list[Any]:
    cells = [cell[0] for cell in _cells(text, line)]
    if len(cells) > len(columns):
        _fail(line, 'this row has %d cells and the table has %d column%s. Put a value that contains a dot in quotes.' % (len(cells), len(columns), '' if len(columns) == 1 else 's'))
    return [_typed(*cell, column, line) for cell, column in zip(cells, columns)] + [None] * (len(columns) - len(cells))


def _table(rows: Sequence[tuple[int, str]], at: _Block) -> dict[str, Any]:
    if not rows:
        _fail(at, 'a table begins with a line of column names.')
    columns = _columns(rows[0][1], rows[0][0])
    return {'columns': columns, 'rows': [_row(text, line, columns) for line, text in rows[1:]]}


def _list_table(names: Sequence[str]) -> dict[str, Any]:
    """Names alone: one column, drawn without its heading."""
    return {'columns': [{'id': 'field', 'label': 'field'}], 'rows': [[name] for name in names], 'header': False}


def _paragraphs(lines: Sequence[str]) -> str:
    """The text of a note for a card: lines that follow each other are one paragraph, unless one begins a heading, a list item or a quotation."""
    out: list[str] = []
    fresh = True
    for line in (text.strip() for text in lines):
        if line and (fresh or re.match(r'(?:#|[-*+] |\d+[.)] |>)', line)):
            out.append(line)
        elif line:
            out[-1] += ' ' + line
        fresh = not line or line.startswith('#')
    return LINE_BREAK.join(out)


# -- a file ---------------------------------------------------------------------------------------------------------------------------------------------------

@dataclass(eq=False)
class _Item:
    """A declaration."""
    home: '_File'
    at: _Block
    kind: str                               # element, relation, data, selection, view, template; or a kind that is passed over
    name: str = ''
    role: str = ''
    title: str | None = None
    id: str = ''
    props: dict[str, Any] = field(default_factory=dict)
    said: dict[str, Any] = field(default_factory=dict)             # the properties before any default was added
    source: _Ref | None = None
    template: _Ref | None = None
    table: dict[str, Any] | None = None
    words: list[str] = field(default_factory=list)                 # notes and a draft, which the card shows when it has no table
    members: list['_Item'] = field(default_factory=list)
    ends: list[tuple[_Ref, str, dict[str, Any]]] = field(default_factory=list)
    recipe: str = ''                        # of a view
    columns: list[dict[str, Any]] | None = None
    shown: list[Any] = field(default_factory=list)                 # the items declared in the view and its uses, in order
    defaults: list[tuple[str, str, dict[str, Any]]] = field(default_factory=list)


@dataclass(eq=False)
class _Use:
    ref: _Ref
    name: str
    title: str | None
    props: dict[str, Any]


class _File:
    def __init__(self, text: str, name: str = '', files: Files | None = None) -> None:
        self.name, self.files = name, files
        self.active = files is None or name == files.entry          # the work area of an included file is not in force
        self.version, self.includes = '', []
        self.items: list[_Item] = []                                # elements, relations, data and selections, in order
        self.views: list[_Item] = []
        self.names: dict[str, _Item | _Use] = {}
        self.topics: dict[str, _Item] = {}                          # the first topic of a mind map, which has the name of its view
        self.waiting: list[tuple[_Item, str]] = []                  # items without a name of their own, and what to call them
        self.defaults: list[tuple[str, str, dict[str, Any]]] = []
        self.workarea = _Item(self, _Block(_Lines(''), 0, 0, ''), 'workarea')
        self.in_template = self.settled = False
        self.strict = is_short(text)                                # a text in the long form is read here for its names only; it has never been held to one name each
        notes: list[_Item] = []
        for block in _Lines(text).blocks():
            self._read(block, notes)
        self.views += notes
        taken, numbers = set(self.names), {}
        for item, wanted in self.waiting:
            number, item.id = numbers.get(wanted, 2), wanted
            while item.id in taken:
                number, item.id = number + 1, '%s %d' % (wanted, number)
            numbers[wanted] = number
            taken.add(item.id)

    # -- reading the statements

    def _declare(self, item: Any, name: str, at: _Block) -> None:
        held = self.names.get(name)
        if held is None:
            self.names[name] = item
        elif self.strict and isinstance(held, _Item) and isinstance(item, _Item):
            _fail(at, '“%s” is the name of something on line %d already. Write “use %s” to show that again, or choose another name.' % (name, held.at.at + 1, name))

    def _new(self, at: _Block, kind: str, name: str, generated: str, **more: Any) -> _Item:
        item = _Item(self, at, kind, name, **more)
        if name and not self.in_template:
            self._declare(item, name, at)
        item.id = name
        if not name:
            self.waiting.append((item, generated))
        return item

    def _ref(self, tokens: Sequence[_Token], at: _Block) -> _Ref:
        scope = next((n for n, t in enumerate(tokens) if t.kind == '::'), None)
        name = _name(tokens if scope is None else tokens[scope + 1:], at)
        if not name:
            _fail(at, 'a name is missing here.')
        return _Ref(self, None if scope is None else _name(tokens[:scope], at), name, at)

    def _read(self, block: _Block, notes: list[_Item]) -> None:
        word, rest = block.word, block.text[len(block.word):].strip()
        if word not in STATEMENTS:
            _fail(block, '“%s” does not begin with a word that starts a statement, such as erd, mindmap, bar, view, element, connect, data or notes.' % block.text[:60])
        if word == 'version':
            self.version = _whole(rest, block)
        elif word == 'include':
            self.includes.append(_whole(rest, block))
        elif word == 'workarea':
            self.workarea = _Item(self, block, 'workarea', _name(_clauses(rest, block, ('as',))[0][0], block))
            for child in block.children():
                if child.word == 'defaults':
                    self._defaults(child, self.workarea.defaults)
                elif child.text == 'with':
                    self._with(child, self.workarea.props)
        elif word == 'defaults':
            self._defaults(block, self.defaults)
        elif word in ('view', *RECIPES):
            self._view(block, word, rest)
        elif word == 'element':
            self._element(block, rest, None)
        elif word in ('connect', 'relation'):
            self._relation(block, word, rest, None)
        elif word == 'data':
            self._data(block, rest)
        elif word == 'notes':
            note = self._note(block, rest)
            self.items.append(note)
            notes.append(_Item(self, block, 'view', note.name, 'sbn@1', '', note.name, shown=[note]))      # a note outside every view is a view with that text
            if note.name:
                note.id = note.name + ' (text)'
            else:
                self.waiting.append((notes[-1], 'notes'))
        elif word == 'selection':
            item = self._new(block, 'selection', _name(_clauses(rest, block, ())[0][0], block), '')
            self.items.append(item)
            self._withs(block, item.props)
        elif word == 'template':
            (name, role), _title = _clauses(rest, block, ('as',))
            item = self._new(block, 'template', _name(name, block), '', role=_role(role, block))
            self.in_template = True
            self._body(item, block, None)
            self.in_template = False
        elif word in ('document', 'source', 'asset'):                # not needed for a picture, but their names are taken
            self._new(block, word, _name(_clauses(rest, block, ('as', 'from'))[0][0], block), word)

    def _with(self, block: _Block, props: dict[str, Any]) -> None:
        """A ``with`` or ``defaults`` block: each key is a path, or one of the short keys."""
        for child in block.children():
            key, rest, literal = self._key(child)
            path = [key] if literal else SHORT_KEYS.get(key) or key.split('.')
            value = self._value(child, key, rest)
            if path == ['design'] and isinstance(value, dict) and 'state' in value:
                path, value = ['status'], value['state']
            _put(props, path, value, child)
        size = props.get('style', {}).get('font_size') if isinstance(props.get('style'), dict) else None
        measure = _MEASURE.fullmatch(size) if isinstance(size, str) else None
        if measure:                                                   # a point is 1/72 inch and a pixel, the unit of the property, 1/96
            size = float(measure.group(1)) * (4 / 3 if measure.group(2) == 'pt' else 1)
            props['style']['font_size'] = int(size) if size == int(size) else round(size, 3)

    def _withs(self, block: _Block, props: dict[str, Any]) -> None:
        for child in block.children():
            if child.text != 'with':
                _fail(child, '“%s” cannot be written here; only a “with” block can.' % child.text[:60])
            self._with(child, props)

    @staticmethod
    def _key(block: _Block) -> tuple[str, str, bool]:
        found = re.match(r'"((?:[^"]|"")*)"|\S+', block.text)
        quoted = found.group(1) is not None
        return found.group(1).replace('""', '"') if quoted else found.group(), block.text[found.end():].strip(), quoted

    def _value(self, block: _Block, key: str, rest: str) -> Any:
        if long_text_at(rest) == 0:
            close = long_text_close(rest, 0)
            text = '\n'.join([rest[len(close):], *block.source.lines[block.at + 1:block.end]])
            return text.split(close)[0]
        is_text = key.split('.')[-1] == 'description' or key == 'draft.text'
        children = [] if is_text and not rest else block.children()
        if rest:
            if children:
                _fail(children[0], '“%s” has a value already, so nothing can be written under it.' % key)
            if self.in_template and rest.startswith('parameter '):
                return _Parameter(_whole(rest[10:], block))
            return _scalar(rest, block)
        if not children:
            return (is_text and '\n'.join(line for _n, line in block.raw())) or BARE
        if all(c.word == 'item' for c in children):
            return [self._value(c, 'item', c.text[4:].strip()) for c in children]
        if key == 'columns':                                          # the columns of a live dataset, written as a header row
            return _columns(children[0].text, children[0].at)
        out: dict[str, Any] = {}
        for child in children:
            name, inner, _quoted = self._key(child)
            _put(out, [name], self._value(child, name, inner), child)
        return out

    def _defaults(self, block: _Block, into: list[tuple[str, str, dict[str, Any]]]) -> None:
        (owner, role), _title = _clauses(block.text[len('defaults'):], block, ('as',))
        name = _name(owner, block)
        if name not in ('element', 'relation', 'view', 'document', 'workarea'):
            _fail(block, 'defaults are for element, relation, view, document or workarea, not for “%s”.' % name)
        props: dict[str, Any] = {}
        self._with(block, props)
        role_ = _role(role, block)
        into.append((name, RECIPES[ALIASES[role_]][0] if role_ in ALIASES else role_, {k: v for k, v in props.items() if k not in NOT_DEFAULTS}))

    def _view(self, block: _Block, word: str, rest: str) -> None:
        columns = None
        if word == 'view':
            (name, role), title = _clauses(rest, block, ('as',))
            profile = _role(role, block)
            if not profile:
                _fail(block, 'say which type of diagram this is: view %s as sbn::erd' % (_name(name, block) or 'Sales'))
            recipe = ALIASES.get(profile, '')
            if not recipe and profile.startswith('sbn::'):
                _fail(block, '“%s” is not a type of diagram. The short ones are sbn::erd, sbn::mindmap and sbn::bar.' % profile)
        else:
            recipe, tokens = word, _tokens(rest, block)
            header = next((t for t in tokens if t.kind == 'word' and t.value == 'as'), None) if word == 'erd' else None
            if header:                                                # the colons after ``as`` belong to the columns; a title needs a space before its colon
                name, title = [t for t in tokens if t.end <= header.start], None
                given, divided = rest[header.end:].strip(), re.match(r'((?:"(?:[^"]|"")*"|\'(?:[^\']|\'\')*\'|[^"\'])*?)\s+:\s(.*)', rest[header.end:])
                if divided:
                    given, title = divided.group(1).strip(), _whole(divided.group(2), block)
                columns = _columns(given, block.at)
            else:
                (name,), title = _clauses(rest, block, ())
        if recipe:
            profile = RECIPES[recipe][0]
        label = _name(name, block)
        view = self._new(block, 'view', label, recipe or 'view', role=profile, title=title, recipe=recipe, columns=columns)
        self.views.append(view)
        bars: list[list[Any]] = []
        names: set[str] = set()
        parent = None
        if recipe == 'mindmap':
            parent = self._new(block, 'element', '', '%s (topic)' % label if label else 'topic', role='object', title=title or label or PLACEHOLDERS['mindmap'])
            self._show(parent, view)
            self.topics[label] = parent
        for child in block.children():
            word, rest = child.word, child.text[len(child.word):].strip()
            if child.text == 'with':
                self._with(child, view.props)
            elif word == 'element':
                self._element(child, rest, view)
            elif word == 'use' and rest:
                (ref, named), title = _clauses(rest, child, ('named',))
                use = _Use(self._ref(ref, child), _name(named, child), title, {})
                self._withs(child, use.props)
                if use.name:
                    self._declare(use, use.name, child)
                view.shown.append(use)
            elif word in ('connect', 'relation') and rest:
                self._relation(child, word, rest, view)
            elif word == 'notes' and (rest or child.raw()):
                self._show(self._note(child, rest), view)
            elif word == 'data' and (rest or child.raw()):
                view.shown.append(self._data(child, rest))
            elif word == 'defaults' and rest:
                self._defaults(child, view.defaults)
            elif word == 'style' and (rest[:1] in ('"', "'") or rest.endswith('.css')):
                continue
            elif word == 'bind' and ' to ' in rest:
                _fail(child, '“bind” belongs at the left margin, outside every view.')
            elif recipe == 'bar':
                bars.append(self._bar(child, names))
            else:
                self._bare(child, view, parent)
        if recipe == 'bar':
            table = {'columns': [{'id': 'label', 'label': 'label', 'type': 'text'}, {'id': 'value', 'label': 'value', 'type': 'number'}], 'rows': bars}
            data = self._new(block, 'data', '', '%s (rows)' % label, table=table)
            self.items.append(data)
            view.shown.append(data)

    def _bar(self, block: _Block, before: set[str]) -> list[Any]:
        found = _BAR_ROW.fullmatch(block.text)
        value = next((g for g in found.groups()[1:] if g is not None), None) if found else None
        if value is None or not _NUMBER.fullmatch(value.strip()):
            _fail(block, 'a bar is a name followed by a number; “%s” has no number at its end.' % block.text[:60])
        if block.children():
            _fail(block.children()[0], 'nothing can be written under a bar.')
        label = _whole(found.group(1), block)
        while label in before:                                        # bars with the same name stay apart: a mark nobody sees tells them from each other
            label += '\u200b'
        before.add(label)
        return [label, _scalar(value.strip(), block)]

    def _bare(self, block: _Block, view: _Item, parent: _Item | None) -> _Item:
        """A line with just a name: an element of the view's own type."""
        role = RECIPES[view.recipe][1] if view.recipe else self._only(view, 'elements')
        if not role:
            _fail(block, '“%s” does not say what it is. This type of diagram has more than one type of element: write “element %s as …”.' % (block.text[:60], block.text[:60]))
        (name, source), title = _clauses(block.text, block, ('from',))
        return self._declared(block, _name(name, block), role, title, source, [], view, parent)

    @staticmethod
    def _only(view: _Item, kind: str, nested: bool = False) -> str:
        """The one type of element or relation the diagram type has, if it is one; inside an element, the one besides the container."""
        from .graph_view import types
        found = [r for r in types().get(view.role, {}).get(kind) or [] if not nested or r not in ('container', 'note')]
        return found[0] if len(found) == 1 else ''

    def _element(self, block: _Block, rest: str, view: _Item | None, parent: _Item | None = None) -> _Item:
        (name, role, template, source), title = _clauses(rest, block, ('as', 'using', 'from'))
        kind = _role(role, block)
        if not kind and view is not None:
            kind = (RECIPES[view.recipe][1] if view.recipe else self._only(view, 'elements') or parent is not None and self._only(view, 'elements', True)) or ''
        if not kind:
            _fail(block, 'say what this element is, for example “element %s as entity”.' % (_name(name, block) or 'Customer'))
        return self._declared(block, _name(name, block), kind, title, source, template, view, parent)

    def _declared(self, block: _Block, name: str, role: str, title: str | None, source: Sequence[_Token], template: Sequence[_Token], view: _Item | None,
                  parent: _Item | None) -> _Item:
        item = self._new(block, 'element', name, role, role=role, title=title)
        item.source, item.template = self._ref(source, block) if source else None, self._ref(template, block) if template else None
        if not name and title is None:
            item.title = PLACEHOLDERS['mindmap'] if view is not None and view.recipe == 'mindmap' else PLACEHOLDERS.get(role, '<%s>' % role)
        if view is None or role != 'field' or parent is None:          # a field is a row of the card that holds it, not a card
            self._show(item, view)
        elif not self.in_template:
            self.items.append(item)
        if parent is not None and view is not None and view.recipe == 'mindmap':
            branch = self._new(block, 'relation', '', 'branch', role='assoc')
            branch.ends = [(self._local(parent, block), '', {}), (self._local(item, block), '', {})]
            self._show(branch, view)
        elif parent is not None:
            parent.members.append(item)
        self._body(item, block, view)
        return item

    def _local(self, item: _Item, at: _Block) -> _Ref:
        ref = _Ref(self, None, '', at)
        ref.item = item                                                # a branch of a mind map names nothing: it joins two topics that are at hand
        return ref

    def _show(self, item: _Item, view: _Item | None) -> None:
        if not self.in_template:
            self.items.append(item)
            if view is not None:
                view.shown.append(item)

    def _body(self, item: _Item, block: _Block, view: _Item | None) -> None:
        """What is written under an element or a template."""
        rows: list[_Block] = []
        for child in block.children():
            word, rest = child.word, child.text[len(child.word):].strip()
            if child.text == 'with':
                self._with(child, item.props)
            elif word == 'notes' and (rest or child.raw()):
                _name_, title, body = self._note_parts(child, rest)
                item.words += [part for part in (title, body) if part]
            elif child.text == 'data':
                item.table = _table(child.rows(), child)
            elif child.text == 'fields':
                item.table = _list_table([_whole(text, line) for line, text in child.rows()])
            elif word == 'draft' and rest in ('', 'fields', 'table') and (rest or child.raw()):
                item.words += [line for _n, line in child.raw() if line]
            elif word == 'element' and rest:
                if self.in_template:
                    nested = self._element(child, rest, None)
                    item.members.append(nested)
                    self.waiting = [w for w in self.waiting if w[0] is not nested]
                else:
                    self._element(child, rest, view, item)
            elif view is not None and view.recipe == 'mindmap':
                self._bare(child, view, item)
            elif view is not None and view.recipe == 'erd':
                rows.append(child)
            else:
                _fail(child, '“%s” cannot be written under an element here. A list of fields begins with the line “fields”, a table with “data”.' % child.text[:60])
        if rows:
            if item.table or item.source:
                _fail(rows[0], 'these fields are written twice: “%s” has a table already.' % item.name)
            nested = next((c for r in rows for c in r.children()), None)
            if nested:
                _fail(nested, 'nothing can be written under a field.')
            columns = view.columns or [{'id': c, 'label': c} for c in ERD_COLUMNS]
            cells = [_row(r.text, r.at, columns) for r in rows]
            item.table = {'columns': view.columns, 'rows': cells} if view.columns else _list_table([row[0] for row in cells])

    def _note_parts(self, block: _Block, rest: str) -> tuple[str, str, str]:
        (name,), title = _clauses(rest, block, ())
        if len(name) > 1 and name[-1].value.startswith('@') and name[-2].value == 'text':        # the text is in another file (chapter 13)
            name = name[:-2]
        return _name(name, block), re.sub(r'^#{1,6}\s*', '', title or ''), _paragraphs([line for _n, line in block.raw()])

    def _note(self, block: _Block, rest: str) -> _Item:
        name, title, body = self._note_parts(block, rest)
        note = self._new(block, 'element', name, 'note', role='note', title=title or name)
        note.words = [body] if body else []
        return note

    def _data(self, block: _Block, rest: str) -> _Item:
        (name, role, source), _title = _clauses(rest, block, ('as', 'from'))
        label = _name(name, block)
        if not label:
            _fail(block, 'a table that stands on its own needs a name: data Measurements')
        item = self._new(block, 'data', label, '', role=_role(role, block))
        item.source = self._ref(source, block) if source else None
        rows = block.rows()
        if rows and rows[0][1] == 'with' or item.source:
            self._withs(block, item.props)
            held = item.props.get('snapshot') if 'columns' not in item.props and isinstance(item.props.get('snapshot'), dict) else item.props
            if 'columns' in held:
                item.table = {'columns': held['columns'], 'rows': held.get('rows', [])}
                item.props = {k: v for k, v in item.props.items() if k not in ('columns', 'rows')}
        else:
            item.table = _table(rows, block)
        self.items.append(item)
        return item

    def _relation(self, block: _Block, word: str, rest: str, view: _Item | None) -> None:
        if word == 'connect':
            (first, first_at, second, second_at, role, named), title = _clauses(rest, block, ('at', 'to', 'at', 'as', 'named'))
            if not first or not second:
                _fail(block, 'a connection names two things: connect Customer to Order')
            kind = _role(role, block) or (RECIPES[view.recipe][2] if view and view.recipe else view is not None and self._only(view, 'relations')) or ''
            if not kind:
                _fail(block, 'say what type of connection this is, for example “as assoc”.')
            item = self._new(block, 'relation', _name(named, block), 'connection', role=kind, title=title)
            item.ends = [(self._ref(first, block), _name(first_at, block), {}), (self._ref(second, block), _name(second_at, block), {})]
            if not item.name and title is None:
                item.title = self._relation_name(kind) if role else ''
            self._withs(block, item.props)
        else:
            (name, role), title = _clauses(rest, block, ('as',))
            if not role:
                _fail(block, 'say what type of relation this is: relation %s as assoc' % _name(name, block))
            item = self._new(block, 'relation', _name(name, block), 'relation', role=_role(role, block), title=title)
            for child in block.children():
                if child.word == 'endpoint':
                    (ref, member), _title = _clauses(child.text[len('endpoint'):], child, ('at',))
                    item.ends.append((self._ref(ref, child), _name(member, child), {}))
                    self._withs(child, item.ends[-1][2])
                elif child.text == 'with':
                    self._with(child, item.props)
                else:
                    _fail(child, '“%s” cannot be written under a relation; only “endpoint” and “with” can.' % child.text[:60])
        for side in ('source', 'target'):                             # what is said of an end of the connection (the codex's own place for it)
            if isinstance(item.props.get(side), dict):
                _put(item.props, ['qualifiers', side], item.props.pop(side), block)
        self._show(item, view)

    @staticmethod
    def _relation_name(role: str) -> str:
        from .relations import relation_role
        return str((relation_role(role) or {}).get('name') or role)

    # -- references, templates and defaults

    def _find(self, ref: _Ref) -> tuple[str | None, str, _Item | None]:
        """What a reference leads to: the file as the reference writes it, the name there in the long form, and the item when its file is at hand."""
        if getattr(ref, 'item', None) is not None:
            return None, ref.item.id, ref.item
        home: _File | None = ref.home
        if ref.file is not None:
            target = posixpath.normpath(posixpath.join(posixpath.dirname(home.name), ref.file))
            home = home.files.read(target) if home.files is not None and target in home.files else None
            if home is None:                                          # the file that is missing or has a mistake is reported where the files are joined
                return ref.file, ref.name, None
        item: Any = home.names.get(ref.name) or next((i for i in home.items if i.props.get('id') == ref.name), None)
        if isinstance(item, _Use):
            file, name, item = home._find(item.ref)
            return (file if ref.file is None else ref.file), name, item
        if item is not None and item.kind == 'view' and ref.name in home.topics:
            item = home.topics[ref.name]
        if item is None:
            where = 'this file' if ref.file is None else '“%s”' % ref.file
            _fail(ref.at, 'there is nothing named “%s” in %s.' % (ref.name, where))
        return ref.file, item.id, item

    def _from_template(self, item: _Item, chain: tuple[_Item, ...] = ()) -> None:
        template = self._find(item.template)[2] if item.template else None
        if template is None:
            return
        if template.kind != 'template':
            _fail(item.at, '“%s” is not a template.' % template.name)
        if template in chain:
            _fail(item.at, 'the template “%s” uses itself.' % template.name)
        given, wanted = item.props.pop('arguments', {}), template.props.get('parameters', {})
        given, wanted = given if isinstance(given, dict) else {}, wanted if isinstance(wanted, dict) else {}
        unknown = next((key for key in given if key not in wanted), None)
        if unknown is not None:
            _fail(item.at, 'the template “%s” has no parameter “%s”.' % (template.name, unknown))
        values = {key: given.get(key, spec.get('default', MISSING) if isinstance(spec, dict) else MISSING) for key, spec in wanted.items()}
        _under(item.props, self._filled({k: v for k, v in template.props.items() if k != 'parameters'}, values, item.at))
        if item.table is None and item.source is None:
            item.table = template.table
        item.words += template.words
        for child in template.members:
            self._copied(child, item, item.name, values, (*chain, template))

    def _copied(self, child: _Item, owner: _Item, prefix: str, values: Mapping[str, Any], chain: tuple[_Item, ...]) -> None:
        """An element of a template as a new element of its instance, named after both."""
        name = ('%s %s' % (prefix, child.name or child.role)).strip()
        made = _Item(self, owner.at, 'element', name, child.role, child.title if child.title is not None else child.name, name, self._filled(child.props, values, owner.at),
                     source=child.source, template=child.template, table=child.table, words=list(child.words))
        self._declare(made, name, owner.at)
        self.items.insert(self.items.index(owner) + 1 + len(owner.members), made)
        owner.members.append(made)
        for view in self.views:
            if owner in view.shown and made.role != 'field':
                view.shown.insert(view.shown.index(owner) + 1, made)
        self._from_template(made, chain)
        for inner in child.members:
            self._copied(inner, made, name, values, chain)

    def _filled(self, value: Any, values: Mapping[str, Any], at: _Block) -> Any:
        """A template's properties with the values of its parameters; one that has no value leaves its property out."""
        if isinstance(value, _Parameter):
            if value.name not in values:
                _fail(at, 'the template uses the parameter “%s”, which it does not declare.' % value.name)
            return values[value.name]
        if isinstance(value, dict):
            return {k: v for k, v in ((k, self._filled(v, values, at)) for k, v in value.items()) if v is not MISSING}
        if isinstance(value, list):
            return [v for v in (self._filled(v, values, at) for v in value) if v is not MISSING]
        return value

    def _table_of(self, data: _Item, seen: tuple[_Item, ...] = ()) -> dict[str, Any] | None:
        """The rows of a dataset; for a live source, which a picture cannot ask, the columns the file says it has."""
        if data.table is not None:
            return data.table
        if data in seen:
            _fail(data.at, '“%s” takes its data from itself.' % data.name)
        source = self._find(data.source)[2] if data.source else None
        if source is not None and source.kind == 'data':
            return self._table_of(source, (*seen, data))
        mapping = data.props.get('mapping')
        return {'columns': [{'id': key, 'label': key} for key in mapping], 'rows': []} if isinstance(mapping, dict) and mapping else None

    @staticmethod
    def _chosen(defaults: Sequence[tuple[str, str, dict[str, Any]]], owner: str, role: str) -> dict[str, Any]:
        """The defaults that apply: a rule for the role before one for all, and among equals the last."""
        out: dict[str, Any] = {}
        for wanted in (role, ''):
            for kind, only, props in reversed(defaults):
                if kind == owner and only == wanted:
                    _under(out, props)
        return out

    def settle(self) -> None:
        if self.settled:
            return
        self.settled = True
        for item in list(self.items):
            if item.kind == 'element':
                self._from_template(item)
        outer = self.workarea.defaults if self.active else []
        for item in self.items:
            if item.kind == 'element' and item.source is not None and item.table is None:
                data = self._find(item.source)[2]
                if data is not None and data.kind != 'data':
                    _fail(item.at, '“%s” is not a table of data. Put the whole name in quotes if “from” is part of it.' % item.source.name)
                item.table = self._table_of(data) if data is not None else None
            item.said = copy.deepcopy(item.props)
            if item.kind in ('element', 'relation'):
                _under(item.props, self._chosen(outer, item.kind, item.role))
                _under(item.props, self._chosen(self.defaults, item.kind, item.role))
        for view in self.views:
            _under(view.props, self._chosen(outer, 'view', view.role))
            _under(view.props, self._chosen(self.defaults, 'view', view.role))
            theme = self.workarea.props.get('style', {}).get('theme') if self.active and isinstance(self.workarea.props.get('style'), dict) else None
            if theme is not None:
                _under(view.props, {'style': {'theme': theme}})
        for item in self.items:
            for ref, member, _props in item.ends:
                self._check_member(self._find(ref)[2], member, ref)

    @staticmethod
    def _check_member(owner: _Item | None, member: str, ref: _Ref) -> None:
        if not member or owner is None:
            return
        table = owner.table or {'columns': [], 'rows': []}
        cells = [row[0] for row in table['rows'] if isinstance(row, list) and row] if owner.kind != 'data' else [c[k] for c in table['columns'] for k in ('id', 'label') if k in c]
        if member not in cells and not any(member in (m.name, m.title, m.id) for m in owner.members) and 'members' not in owner.props:
            _fail(ref.at, '“%s” has no field named “%s”.' % (owner.title or owner.name, member))

    # -- writing the long form

    def written(self) -> str:
        self.settle()
        out = ['version ' + self.version] if self.version else []
        out += ['include ' + _named(name) for name in self.includes]
        for item in self.items:
            self._write_item(item, out)
        for view in self.views:
            self._write_view(view, out)
        return '\n'.join(out) + '\n'

    def _write_item(self, item: _Item, out: list[str]) -> None:
        props = dict(item.props)
        if item.title is not None and 'title' not in props and item.title != item.id:
            props['title'] = item.title
        if item.kind == 'relation' and item.title == '' and not item.props.get('title'):
            props['title'] = self._relation_name(item.role)
            props = _under(copy.deepcopy(props), {'label': {'visible': False}})      # nothing is written on a line that was given no words
        if item.table is not None:
            table = {'columns': item.table['columns'], 'rows': item.table['rows']}
            if item.kind == 'data':
                props.update(table)
            else:
                props.setdefault('data', table)
                if item.table.get('header') is False:
                    props = _under(copy.deepcopy(props), {'table': {'header': False}})
        if item.words and 'description' not in props:
            props['description'] = LINE_BREAK.join(item.words)
        if item.members and 'members' not in props:
            props['members'] = [{'id': member.id} for member in item.members]
        out.append('')
        out.append('%s %s%s' % (item.kind, _named(item.id), ' as ' + _named(item.role) if item.role else ''))
        _write_with(props, 1, out)
        for ref, member, inner in item.ends:
            file, name, _item = self._find(ref)
            out.append('    endpoint ' + _reference(file, name) + (' at ' + _named(member) if member else ''))
            _write_with(inner, 2, out)

    def _write_view(self, view: _Item, out: list[str]) -> None:
        props = copy.deepcopy(view.props)
        props.setdefault('title', view.title if view.title is not None else view.id)
        uses: list[tuple[str, str, dict[str, Any]]] = []
        listed: list[dict[str, str]] = []
        seen = set()
        for entry in view.shown:
            file, name, item = self._find(entry.ref) if isinstance(entry, _Use) else (None, entry.id, entry)
            own = dict(entry.props) if isinstance(entry, _Use) else {k: v for k, v in entry.props.items() if k in APPEARANCE}
            if item is None or item.kind in ('element', 'relation'):
                if isinstance(entry, _Use) and entry.title:
                    own.setdefault('title', entry.title)
                uses.append((_reference(file, name), entry.name if isinstance(entry, _Use) else '', _under(own, self._view_defaults(view, props, item))))
                seen.add((file, name))
            else:                                                     # a dataset, or a view inside a panel
                listed.append({'id': name, **({'file': file} if file is not None else {})})
        if 'selection' not in view.props:
            self._check_ends(view, seen)
        if view.recipe == 'bar':
            _under(props, {'projection': {'options': {'records': listed, 'mark': 'bar', 'x': 'label', 'y': 'value'}}})
        if listed or not uses and view.recipe:
            selection = props.setdefault('selection', {})
            if isinstance(selection, dict):
                include = selection.get('include')
                selection['include'] = (include if isinstance(include, list) else []) + listed
        out.append('')
        out.append('view %s as %s' % (_named(view.id), _named(view.role)))
        _write_with(props, 1, out)
        for target, name, own in uses:
            out.append('    use ' + target + (' named ' + _named(name) if name else ''))
            _write_with(own, 2, out)

    def _view_defaults(self, view: _Item, props: Mapping[str, Any], item: _Item | None) -> dict[str, Any]:
        """What a view gives to something it shows and the thing does not say itself: the view's defaults, then the font the view is written in."""
        kind, role = (item.kind, item.role) if item is not None else ('element', '')
        found = self._chosen(view.defaults, kind, role)
        style = props.get('style')
        font = {k: style[k] for k in ('font', 'font_size') if k in style} if isinstance(style, Mapping) else {}
        if kind == 'element' and font:
            _under(found, {'style': font})
        if (item is None or item.home is not self) and self.active:   # the work area of the opened file reaches what it shows from others
            _under(found, self._chosen(self.workarea.defaults, kind, role))
        if item is not None and item.home is not self:
            item.home.settle()
        return _without(found, item.said) if item is not None else found

    def _check_ends(self, view: _Item, seen: set[tuple[str | None, str]]) -> None:
        for entry in view.shown:
            if not isinstance(entry, _Use) and entry.kind == 'relation':
                for ref, _member, _props in entry.ends:
                    file, name, item = self._find(ref)
                    if (file, name) not in seen and not (item is not None and any(item in e.members for e in view.shown if isinstance(e, _Item))):
                        _fail(ref.at, '“%s” is not shown in “%s”. Add the line “use %s” to that view.' % (ref.name, view.name or view.id, ref.name))


@dataclass
class _Parameter:
    name: str


# -- the long form --------------------------------------------------------------------------------------------------------------------------------------------

def _named(value: str) -> str:
    """A name in quotes."""
    return '"' + value.replace('"', '""') + '"'


def quoted(value: str) -> str:
    """A text as the last word of a line. One that has a line break is a long text."""
    return '"""' + LONG_EDGE + value + LONG_EDGE + '"""' if '\n' in value else _named(value)


def _reference(file: str | None, name: str) -> str:
    return _named(name) if file is None else _named(file) + '::' + _named(name)


def _write_with(props: Mapping[str, Any], depth: int, out: list[str]) -> None:
    if props:
        out.append('    ' * depth + 'with')
        for key, value in props.items():
            _write(key, value, depth + 1, out)


def _write(key: str, value: Any, depth: int, out: list[str]) -> None:
    lead = '    ' * depth + (key if re.fullmatch(r'[^\s"\']+', key) else _named(key))
    if isinstance(value, _Parameter):
        value = 'parameter ' + value.name
    if value is BARE:
        out.append(lead)
    elif isinstance(value, (dict, list)):
        if not value:
            out.append(lead + (' empty list' if isinstance(value, list) else ' empty record'))
            return
        out.append(lead)
        for inner, part in value.items() if isinstance(value, dict) else (('item', part) for part in value):
            _write(inner, part, depth + 1, out)
    elif isinstance(value, bool) or value is None:
        out.append(lead + (' null' if value is None else ' true' if value else ' false'))
    else:
        out.append(lead + ' ' + (quoted(value) if isinstance(value, str) else repr(value)))
