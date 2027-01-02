##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################
"""Checks ScratchBird Notation text before Studio takes database facts from it.

Catalogs, data and designs come back to Studio as notation files that a person may have edited. ``admit`` reads such files, refuses what is not sound and
returns the elements, relations and views with the place of each in its file. It is written from the notation's standard (``standard/language``, chapters 9
and 10, and the property codex), which is under the PostgreSQL Licence.

What it is strict about is what Studio reads: statements, indentation, quotes, names, identities, includes, references, and the facts of elements and
relations. Settings of views and of how things look are not read here. Their structure and their references are checked, and the rest is left alone. The rules
of each diagram type (NT-VER-3 of docs/NOTATION_TOOLS.md) are not checked here.

``ddn_render/parse.py`` reads the same notation for drawing. It is forgiving on purpose, and keeps no places, so it cannot be used for this.
"""
import json
import posixpath
import re
import time
import unicodedata
from bisect import bisect_left
from collections import Counter
from functools import lru_cache
from pathlib import Path

from . import ddn_source as ddn

MAX_FILES, MAX_VIEWS, MAX_DEFINITIONS, MAX_UNITS, MAX_DEPTH = 64, 2048, 100000, 2000000, 64
MAX_DIAGNOSTICS = 16

# White space as the notation's reference reader counts it. Python's own list is a little different.
SPACE = ' \t\n\v\f\r\u00a0\u1680\u2000\u2001\u2002\u2003\u2004\u2005\u2006\u2007\u2008\u2009\u200a\u2028\u2029\u202f\u205f\u3000\ufeff'
_QUOTED = r'"(?:[^"]|"")*"|' + r"'(?:[^']|'')*'"
_WORD = re.compile(r'(?P<space>[' + re.escape(SPACE) + r']+)|(?P<quoted>' + _QUOTED + r')|(?P<scope>::)|(?P<colon>:)|(?P<word>(?:[^:' + re.escape(SPACE) + r'])+)')
_KEY = re.compile(r'(?P<quoted>' + _QUOTED + r')|(?P<word>[^' + re.escape(SPACE) + r']+)')
_NUMBER = re.compile(r'[+-]?[0-9]+(\.[0-9]+)?([eE][+-]?[0-9]+)?')
_LITERAL = re.compile(r'(?:notes(?=[\s:]|$)|draft(?= +(?:fields|table)[ \t]*$|[ \t]*$)|fields(?=[ \t]*$)|data(?=\s|$))')

# The first part of every property an element or relation may carry (property codex, owner "definition"), and the short keys of chapter 9.
_DEFINITION = frozenset('''acceptance acceptance_history access arguments background category column_visibility constraints content core_type data decorations defaults
    description design document domain draft endpoints extensions facets id incomplete members metadata model name notes properties qualifiers revision role
    semantic_digest shadow stroke style symbol table tags template text title values look font font-size status'''.split())
_FIELD_CONTENT = frozenset('parent ordinal domain schema datatype key constraints comment nullable'.split())
_MARKS = frozenset('none open filled triangle diamond one zeroone many zeromany range port junction'.split())
_ENFORCEMENT = frozenset('database application expected none undecided'.split())
_TEXT_KEYS = frozenset(('title', 'description', 'name'))                 # properties whose value may be written as lines of text under the key
_REFERENCE_LISTS = frozenset(('include', 'exclude', 'records', 'members', 'dependencies'))
_REFERENCE = frozenset(('file', 'name', 'id', 'revision'))
_RECIPES = frozenset(('erd', 'mindmap', 'bar'))
_NAMED = frozenset(('workarea', 'data', 'source', 'asset', 'template', 'selection', 'document', 'notes'))      # other statements that declare a name
_NODES = frozenset(('element', 'relation', 'view', 'data', 'source'))
_VERSIONS = {'sbnd_v1.00', 'sbna_v1.00', 'sbnn_v1.00'}
_STANDARD = Path(__file__).parent.parent / 'ddn_render/resources/standard'


@lru_cache(maxsize=1)
def registered():
    """The element types, connector types and view types of the standard."""
    names = json.loads((_STANDARD / 'roles.json').read_text(encoding='utf-8'))
    views = json.loads((_STANDARD / 'diagram-types.json').read_text(encoding='utf-8'))
    return frozenset(names['elements']), frozenset(names['relations']), frozenset(views) | {'sbn'}


class Refused(ValueError):
    """The text is not sound. ``diagnostics`` says what and where (UTF-16 offsets, as the editor counts), never with the text itself."""

    def __init__(self, message, diagnostics=()):
        super().__init__(message)
        self.diagnostics = list(diagnostics)[:MAX_DIAGNOSTICS]


class TooLong(Refused):
    """The time limit was reached. It says nothing about the text."""

    def __init__(self):
        super().__init__('Reading this notation takes too long')


class _Line:
    """A statement or property with what stands indented under it. Places are in characters of the file."""
    __slots__ = ('text', 'start', 'begin', 'end', 'indent', 'children', 'body', 'level')

    def __init__(self, text, start, begin, indent):
        self.text, self.start, self.begin, self.end, self.indent = text, start, begin, begin, indent
        self.children, self.body, self.level = [], None, None


class Row:
    """One declaration: what it is, where it stands and what it says."""
    __slots__ = ('kind', 'id', 'file', 'role', 'name', 'facts', 'line', 'connects')

    def __init__(self, kind, identity, file, role, name, facts, line, connects=False):
        self.kind, self.id, self.file, self.role, self.name, self.facts, self.line, self.connects = kind, identity, file, role, name, facts, line, connects


class Document:
    """One admitted file: its declarations in order, and the place of each by identity."""

    def __init__(self, name, text):
        self.name, self.text = name, text
        self.records, self.places, self.names = [], {}, {}
        self._wide = None

    def units(self, offset):
        """A place in characters as the editor and the browser count it, in UTF-16 units."""
        if self._wide is None:
            self._wide = [] if self.text.isascii() else [n for n, char in enumerate(self.text) if char > '\uffff']
        return offset + bisect_left(self._wide, offset) if self._wide else offset

    def raw(self, identity):
        place = self.places.get(identity)
        return None if place is None else self.text[place[0]:place[1]]


def _unquoted(text):
    return text[1:-1].replace(text[0] * 2, text[0])


class _Reader:
    """Reads one file into declarations and collects what is wrong with it."""

    def __init__(self, name, text, deadline):
        self.doc, self.deadline = Document(name, text), deadline
        self.problems, self.model, self.includes, self.names, self.references = [], [], [], {}, []
        self.count, self.version, self.twice = 0, None, 0
        self.top = self._lines()

    def problem(self, code, offset):
        if len(self.problems) < MAX_DIAGNOSTICS:
            self.problems.append({'code': code, 'source': self.doc.name, 'offset': self.doc.units(offset)})

    def unsound(self, code, offset):
        """The text can be read, but what it says is not admitted."""
        if len(self.model) < MAX_DIAGNOSTICS:
            self.model.append({'code': code, 'source': self.doc.name, 'offset': self.doc.units(offset)})

    # Lines -----------------------------------------------------------------

    def _lines(self):
        text, root = self.doc.text, _Line('', 0, 0, -1)
        stack, at, size, literal, turn = [root], 0, len(text), None, 0
        first = True
        while at < size:
            turn += 1
            if not turn % 2048 and time.monotonic() > self.deadline:
                raise TooLong()
            close = text.find('\n', at)
            after = size if close < 0 else close + 1
            line = text[at:size if close < 0 else close]
            if line.endswith('\r'):
                line = line[:-1]
            content = line.lstrip(SPACE)
            start, begin, at = at + len(line) - len(content), at, after
            lead = text[begin:start]
            if first and lead.startswith('\ufeff'):
                lead = lead[1:]
            first = first and not content
            if not content:
                if literal is not None:
                    literal.body.append(line)
                continue
            indent = len(lead)
            if literal is not None:
                if indent > literal.indent:                              # notes, rows and lines of text: nothing in them is a statement
                    literal.body.append(line)
                    continue
                literal = None
            if content.startswith('//'):
                while stack[-1].indent >= indent:
                    stack.pop().end = begin
                continue
            if '\r' in content:
                self.problem('syntax.cr', start)
            if '\t' in lead:
                self.problem('syntax.tab', start)
            while stack[-1].indent >= indent:
                stack.pop().end = begin
            parent = stack[-1]
            if indent != (0 if parent is root else indent if parent.level is None else parent.level):
                self.problem('syntax.child' if parent is root and parent.level is None else 'syntax.indent', start)
                continue                                                 # it belongs nowhere, so it is not read further
            if len(stack) > MAX_DEPTH:
                raise Refused('Invalid SBN source', [*self.problems, {'code': 'syntax.depth', 'source': self.doc.name, 'offset': self.doc.units(start)}])
            parent.level = indent
            node = _Line(content.rstrip(SPACE), start, begin, indent)
            parent.children.append(node)
            stack.append(node)
            if self._is_literal(node, stack):
                node.body, literal = [], node
                if node.text.startswith('notes') and not self._has_title(node):
                    self.problem('syntax.statement', start)
        for node in stack:
            node.end = size
        return root.children

    def _has_title(self, node):
        """Whether the heading of a note has its title, after a space and a colon. Quotes that do not match are reported elsewhere."""
        parts = self._words(node, len('notes'))
        return parts is None or [part[0] for part in parts[-2:]] == ['space', 'colon']

    @staticmethod
    def _is_literal(node, stack):
        """Whether what stands under this line is text or rows, which nothing may read as statements."""
        owner = re.split(r'[\s:]', stack[1].text, maxsplit=1)[0]
        inside = any(line.text == 'with' or line.text.startswith('with ') for line in stack[1:-1])
        if not inside:
            return bool(_LITERAL.match(node.text)) and (len(stack) > 2 or owner in ('notes', 'data')) and not (owner == 'data' and re.search(r'\sfrom\s', node.text))
        # Lines of text under a key: only directly in a ``with`` block. Deeper down the same words are keys of records.
        return node.text in _TEXT_KEYS and stack[-2].text.split(None, 1)[0] == 'with' and owner not in ('defaults',)

    # Headers ---------------------------------------------------------------

    def _words(self, node, skip):
        """The parts of a statement after its keyword, or ``None`` when quotes do not match."""
        text, at, parts, glued = node.text, skip, [], False
        while at < len(text):
            found = _WORD.match(text, at)
            kind, value = found.lastgroup, found.group()
            if kind == 'word' and (value[0] in '"\'' and not glued or glued == 'quoted') or kind == 'quoted' and glued in ('word', 'quoted'):
                if kind == 'quoted' and glued == 'word':                # a quote inside a word is a letter of it
                    kind = 'word'
                else:
                    return None
            parts.append((kind, value, node.start + at, at))
            if kind == 'colon':
                break                                                   # what follows is the title, whatever it holds
            glued, at = False if kind in ('space', 'scope') else kind, found.end()
        return parts

    def _header(self, node, keyword, clauses, title=True):
        """The name, the clauses and the title of a statement, each as ``(value, quoted, offset)``; a wrong one gives ``None``."""
        parts = self._words(node, len(keyword))
        if parts is None:
            return None
        spans, now, rest = {'': []}, '', None
        for part in parts:
            kind, value = part[0], part[1]
            if kind == 'colon':
                rest = node.text[part[3] + 1:].strip(SPACE)
                break
            if kind == 'word' and value in clauses:
                if value in spans:
                    return None
                now = value
                spans[now] = []
            else:
                spans[now].append(part)
        out = {}
        for clause, found in spans.items():
            value = self._value_of(found)
            if value is None and (clause or found and any(p[0] != 'space' for p in found)):
                return None
            out[clause] = value
        if rest is not None:
            if not title:
                return None
            if rest[:1] in ('"', "'") and rest:
                if not re.fullmatch(_QUOTED, rest):
                    return None
                rest = _unquoted(rest)
            out['title'] = rest
        return out

    @staticmethod
    def _value_of(parts):
        while parts and parts[0][0] == 'space':
            parts = parts[1:]
        while parts and parts[-1][0] == 'space':
            parts = parts[:-1]
        if not parts:
            return None
        cut = next((n for n, part in enumerate(parts) if part[0] == 'scope'), None)
        file = None
        if cut is not None:
            if cut == 0 or cut == len(parts) - 1:
                return None
            head = parts[:cut]
            if any(part[0] == 'quoted' for part in head) and len(head) > 1:
                return None
            file = _unquoted(head[0][1]) if head[0][0] == 'quoted' else ''.join(part[1] for part in head)
            first, parts = parts[0], parts[cut + 1:]
        else:
            first = parts[0]
        if parts[0][0] == 'quoted':
            if len(parts) > 1:
                return None
            return _unquoted(parts[0][1]), True, first[2], file
        if any(part[0] == 'scope' for part in parts):
            return None
        return ''.join(part[1] for part in parts), False, first[2], file

    # Values ----------------------------------------------------------------

    def _property(self, node):
        """The key of a property line, whether it was quoted, and the text after it."""
        found = _KEY.match(node.text)
        key = found.group()
        rest = node.text[found.end():]
        quoted = found.lastgroup == 'quoted'
        if quoted and rest and rest[0] not in SPACE or not quoted and key[0] in '"\'':
            return None
        return _unquoted(key) if quoted else key, quoted, rest.strip(SPACE)

    @staticmethod
    def _quoted_or_plain(rest):
        """A text value; ``None`` when its quotes do not match."""
        if rest[:1] in ('"', "'") and rest:
            return _unquoted(rest) if re.fullmatch(_QUOTED, rest) else None
        return rest

    def _free(self, node, rest, root, depth=0):
        """A value of any type: what ``metadata.x_record`` holds, or a setting that is carried along."""
        if depth > MAX_DEPTH:
            raise Refused('Invalid SBN source', [{'code': 'syntax.depth', 'source': self.doc.name, 'offset': self.doc.units(node.start)}])
        if node.body is not None:
            return self._text(node)
        if rest:
            if node.children:
                self.problem('syntax.child', node.children[0].start)
            if rest[0] in '"\'':
                value = self._quoted_or_plain(rest)
                if value is None:
                    self.problem('property.value', root.start)
                return value
            return _typed(rest)
        if not node.children:
            return {}
        items, record = [], {}
        for child in node.children:
            read = self._property(child)
            if read is None:
                self.problem('property.value', root.start)
                continue
            key, quoted, value = read
            if key == 'item' and not quoted:
                items.append(self._free(child, value, root, depth + 1))
            elif key in record:
                self.problem('property.duplicate', child.start)
            else:
                record[key] = self._free(child, value, root, depth + 1)
        if items and record:
            self.problem('property.value', root.start)
        return items if items else record

    @staticmethod
    def _text(node):
        """Lines of text under a key, without the indentation they share and without empty lines at the end."""
        lines = list(node.body)
        while lines and not lines[-1].strip(SPACE):
            lines.pop()
        cut = next((len(line) - len(line.lstrip(' ')) for line in lines if line.strip(SPACE)), 0)
        return '\n'.join(line[cut:] if not line[:cut].strip(' ') else line.lstrip(' ') for line in lines)

    def _settings(self, statement, definition, role=None):
        """The ``with`` blocks of a declaration as one record."""
        out = {}
        for block in statement.children:
            if block.text != 'with' and not block.text.startswith('with '):
                continue
            seen = set()                                                 # a later block may say a thing again, and then it counts
            for line in block.children:
                read = self._property(line)
                if read is None:
                    self.problem('property.value', line.start)
                    continue
                key, quoted, rest = read
                path = [key] if quoted else key.split('.')
                if not all(path):
                    self.problem('property.unknown', line.start)
                    continue
                if definition and path[0] not in _DEFINITION:
                    self.problem('property.unknown', line.start)
                    continue
                if tuple(path) in seen:
                    self.problem('property.duplicate', line.start)
                    continue
                seen.add(tuple(path))
                if path[0] in ('id', 'title', 'name', 'description') and len(path) == 1:
                    if line.children:
                        self.problem('syntax.child', line.children[0].start)
                    value = self._text(line) if line.body else self._quoted_or_plain(rest)
                    if line.body and rest:
                        self.problem('syntax.child', line.start)
                    if value is None or not rest and not line.body:
                        self.problem('property.value', line.start)
                        continue
                else:
                    value = self._free(line, rest, line)
                if definition and path[0] == 'metadata':
                    self._metadata(line, path, value)
                elif definition and path[0] == 'content':
                    value = self._content(line, path, value, role)
                owner = out
                for part in path[:-1]:
                    owner = owner.setdefault(part, {})
                    if not isinstance(owner, dict):
                        break
                if not isinstance(owner, dict) or isinstance(owner.get(path[-1]), dict) and not isinstance(value, dict):
                    self.problem('property.value', line.start)
                elif isinstance(owner.get(path[-1]), dict):
                    owner[path[-1]].update(value)
                else:
                    owner[path[-1]] = value
                self._find_references(line, path)
        return out

    def _metadata(self, line, path, value):
        if len(path) == 1:
            if not isinstance(value, dict):
                self.problem('property.value', line.start)
                return
            for child in line.children:
                read = self._property(child)
                if read and not read[0].startswith('x_'):
                    self.problem('property.unknown', child.start)
            if 'x_record' in value and not isinstance(value['x_record'], dict):
                self.problem('property.value', line.start)
        elif not path[1].startswith('x_'):
            self.problem('property.unknown', line.start)
        elif path[1:] == ['x_record'] and not isinstance(value, dict):
            self.problem('property.value', line.start)

    def _content(self, line, path, value, role):
        """The two facts of a column that Studio reads: its type, which is a text, and whether it may be empty."""
        facts = value if len(path) == 1 else {path[1]: value}
        if not isinstance(facts, dict):
            self.problem('property.value', line.start)
            return value
        places = {}
        for child in line.children if len(path) == 1 else [line]:
            read = self._property(child)
            if read and role == 'field' and (read[0] if len(path) == 1 else path[1]) not in _FIELD_CONTENT:
                self.problem('property.unknown', child.start)
            elif read:
                places[read[0] if len(path) == 1 else path[1]] = (child, read[2])
        if 'nullable' in facts and len(path) < 3:
            written = places['nullable'][1] if 'nullable' in places else ''
            plain = self._quoted_or_plain(written)
            if plain in ('true', 'false'):
                facts['nullable'] = plain == 'true'
            elif plain == 'null':
                self.unsound('SBN-SCHEMA-TYPE', line.start)
            else:
                self.problem('property.value', line.start)
        if 'datatype' in facts and 'datatype' in places and len(path) < 3:
            child, written = places['datatype']
            if child.children:
                self.problem('property.unknown', child.children[0].start)
            elif written[:1] not in ('"', "'"):                          # a word without quotes names a type that is declared somewhere
                self.references.append((None, written, None, child.start + len(child.text) - len(written), 'datatype'))
        return facts if len(path) == 1 else facts[path[1]]

    # References ------------------------------------------------------------

    def _find_references(self, line, path):
        """Every place under this setting where the notation expects a reference."""
        pending = [(line, path[-1])]
        while pending:
            node, key = pending.pop()
            for child in node.children:
                read = self._property(child)
                if read is None:
                    continue
                name, quoted, _rest = read
                if name == 'item' and not quoted and key in _REFERENCE_LISTS or name == 'definition' and key == 'item':
                    self._reference(child, line)
                elif name != 'x_record':
                    pending.append((child, name if quoted or name != 'item' else key if key == 'item' else 'item'))

    def _reference(self, node, root):
        found = {}
        read = self._property(node)
        if read and read[2]:                                             # written on one line, as a name
            parts = self._words(node, len(node.text) - len(read[2]))
            value = self._value_of(parts) if parts else None
            if value is None:
                self.problem('property.value', root.start)
            else:
                self.references.append((value[3], value[0], None, value[2], None))
            return
        for child in node.children:
            read = self._property(child)
            if read is None:
                continue
            key, _quoted, rest = read
            value = self._quoted_or_plain(rest)
            if key not in _REFERENCE:
                self.problem('property.unknown', child.start)
            elif not value or child.children:
                self.problem('property.value', root.start)
            else:
                found[key] = (value, child.start + len(child.text) - len(rest))
        if 'revision' in found:                                          # Studio keeps no revisions, so it cannot tell whether this one is meant
            self.unsound('SBN-REFERENCE-REVISION', root.start)
        if 'id' in found or 'name' in found:
            file = found['file'][0] if 'file' in found else None
            if file is not None and _inside(self.doc.name, file) is None:
                self.problem('property.value', root.start)
                return
            self.references.append((file, found['name'][0] if 'name' in found else None, found['id'][0] if 'id' in found else None,
                                    (found.get('id') or found['name'])[1] if 'name' not in found else found['name'][1], None))
        elif node.children:
            self.problem('property.value', root.start)

    # Statements ------------------------------------------------------------

    def _next(self, kind):
        self.count += 1
        return 'sbn-%s-%d' % (kind, self.count)

    def _declare(self, name, node, identity):
        if name is None:
            return
        name = unicodedata.normalize('NFC', name)
        if name in self.names:
            self.problem('name.duplicate', node.start)
        else:
            self.names[name] = identity

    def read(self):
        for node in self.top:
            if self.version in ('sbna_v1.00', 'sbnn_v1.00'):
                self.problems.clear()                                    # an animation or a file of texts: Studio takes no facts from it
                break
            word = re.match(r'[a-z]+(?=[\s:]|$)', node.text)
            word = word.group() if word else ''
            if word == 'version':
                self._version(node)
            elif word == 'include':
                self._include(node)
            elif word in ('element', 'relation', 'connect'):
                self._definition(node, word)
            elif word == 'view':
                self._view(node)
            elif word in _RECIPES:
                self._recipe(node, word)
            elif word in _NAMED:
                self._other(node, word)
            elif word not in ('defaults', 'style', 'bind'):
                self.problem('syntax.statement', node.start)
        for _again in range(self.twice):
            self.problem('identity.duplicate', 0)
        return self

    def _version(self, node):
        parts = self._header(node, 'version', (), title=False)
        if node.children:
            self.problem('syntax.child', node.children[0].start)
        if parts is None or parts.get('') is None:
            self.problem('syntax.statement', node.start)
        elif self.version is not None:
            self.problem('version.duplicate', node.start)
        elif parts[''][0] not in _VERSIONS:
            self.problem('version.unsupported', node.start)
        else:
            self.version = parts[''][0]

    def _include(self, node):
        parts = self._words(node, len('include'))
        rest = node.text[len('include'):].strip(SPACE)
        place = self._quoted_or_plain(rest) if parts is not None or rest[:1] not in ('"', "'") else None
        if node.children:
            self.problem('syntax.child', node.children[0].start)
        if not place or _inside(self.doc.name, place) is None:
            self.problem('syntax.statement', node.start)
        else:
            self.includes.append(place)

    def _definition(self, node, word, owner=None):
        clauses = {'element': ('as', 'using', 'from'), 'relation': ('as',), 'connect': ('to', 'as', 'named', 'at')}[word]
        if word == 'connect':
            return self._connect(node, owner)
        head = self._header(node, word, clauses)
        kind = word
        identity = self._next(kind)
        if head is None or 'as' not in head or head['as'] is None and word == 'element' or word == 'relation' and head.get('') is None:
            self.problem('syntax.statement', node.start)
            return
        role = head['as'][0] if head['as'][3] is None else head['as'][3] + '::' + head['as'][0]
        facts = self._settings(node, True, role)
        ends = []
        for child in node.children:
            first = child.text.split(None, 1)[0]
            if first == 'endpoint' and word == 'relation':
                end = self._header(child, 'endpoint', ('at',), title=False)
                if end is None or end.get('') is None:
                    self.problem('syntax.statement', child.start)
                    continue
                ends.append(self._end(end['']))
            elif first != 'with' and not (word == 'element' and child.body is not None):
                self.problem('syntax.statement', child.start)
        elements, relations, _views = registered()
        if word == 'element' and role not in elements and not re.fullmatch(r'core::[A-Za-z]+', role):      # a general type of the standard
            self.problem('role.unknown', node.start)
        elif word == 'relation' and role not in relations:
            self.unsound('SBN-SCHEMA-ENUM', node.start)
        if word == 'relation':
            facts['endpoints'] = ends or _list(facts.get('endpoints'))
            self._relation_facts(node, role, facts)
        if head.get('using'):
            self.references.append((head['using'][3], head['using'][0], None, head['using'][2], None))
        if head.get('from'):
            self.references.append((head['from'][3], head['from'][0], None, head['from'][2], None))
        name = head[''][0] if head[''] else None
        row = self._add('definition', identity, role, name, facts, head.get('title'), node, 'relation' if word == 'relation' else 'element')
        if word == 'element':
            self._rows(node, row)
        return row

    def _rows(self, node, row):
        """Columns written as rows. They are columns without the facts Studio needs, so a reader of native facts refuses them; here they only count."""
        for child in node.children:
            if child.body is None or not child.text.startswith(('data', 'fields')):
                if child.body is not None and child.text.startswith('notes'):
                    head = self._header(child, 'notes', ('as', 'from', 'text'))
                    if head is None:
                        self.problem('syntax.statement', child.start)
                    else:
                        self._declare(head[''][0] if head.get('') else None, child, self._next('notes'))
                continue
            lines = [line.strip(SPACE) for line in child.body if line.strip(SPACE)]
            if child.text.startswith('data'):
                if not lines or not lines[0].split('.')[0].split(':')[0].strip('"\' ') == 'field':
                    continue
                lines = lines[1:]
            for line in lines:
                field = Row('definition', self._next('field'), self.doc.name, 'field', None, {'written_as_row': True, 'title': line}, child)
                self.doc.records.append(field)

    def _relation_facts(self, node, role, facts):
        ends = facts['endpoints']
        if len(ends) < 2 or role == 'ref' and len(ends) > 2:
            self.unsound('SBN-PROPERTY-MINITEMS', node.start)
        for end in ends:
            if not isinstance(end, dict) or not isinstance(end.get('definition'), (dict, str)):
                self.problem('property.value', node.start)
        named = facts.get('properties')
        if isinstance(named, dict):
            if any(key in named and named[key] not in _MARKS for key in ('source_mark', 'target_mark')) or 'enforcement' in named and named['enforcement'] not in _ENFORCEMENT:
                self.unsound('SBN-SCHEMA-ENUM', node.start)

    def _end(self, value):
        self.references.append((value[3], value[0], None, value[2], None))
        return {'definition': {'name': value[0], **({'file': value[3]} if value[3] else {})}}

    def _connect(self, node, owner):
        parts = self._words(node, len('connect'))
        identity = self._next('relation')
        if parts is None:
            self.problem('syntax.statement', node.start)
            return
        spans, now, title = {'': []}, '', None
        for part in parts:
            if part[0] == 'colon':
                title = self._quoted_or_plain(node.text[part[3] + 1:].strip(SPACE))
                if title is None:
                    self.problem('syntax.statement', node.start)
                break
            if part[0] == 'word' and part[1] in ('to', 'as', 'named', 'at'):
                now = part[1] + (' ' + now if part[1] == 'at' else '')   # ``at`` belongs to the end it follows
                if now in spans:
                    self.problem('syntax.statement', node.start)
                    return
                spans[now] = []
            else:
                spans[now].append(part)
        values = {key: self._value_of(found) for key, found in spans.items()}
        if any(value is None for value in values.values()) or 'to' not in values or 'as' not in values and owner is None:
            self.problem('syntax.statement', node.start)
            return
        facts = self._settings(node, True)
        facts['endpoints'] = [self._end(values['']), self._end(values['to'])]
        role = values['as'][0] if 'as' in values else None
        if role is not None and role not in registered()[1]:
            self.unsound('SBN-SCHEMA-ENUM', node.start)
        self._relation_facts(node, role, facts)
        return self._add('definition', identity, role, values['named'][0] if 'named' in values else None, facts, title, node, 'relation')

    def _add(self, kind, identity, role, name, facts, title, node, place):
        explicit = facts.pop('id', None)
        if explicit is not None:
            if not explicit:
                self.unsound('SBN-PROPERTY-MINLENGTH', node.start)
            identity = explicit
        if title is not None:
            if 'title' in facts:
                self.problem('property.duplicate', node.start)
            facts['title'] = title
        if any(_length(value) > limit for value, limit in ((identity, 256), (name or '', 256), (facts.get('title') or '', 1024))):
            self.unsound('SBN-PROPERTY-MAXLENGTH', node.start)
        name = name or None
        self._declare(name, node, identity)
        row = Row(kind, identity, self.doc.name, role, name, facts, node, place == 'relation')
        self.doc.records.append(row)
        if identity in self.doc.places:
            self.twice += 1
        elif place in _NODES:
            self.doc.places[identity] = (node.begin, node.end)
        return row

    def _view(self, node):
        head = self._header(node, 'view', ('as',))
        identity = self._next('view')
        if head is None or head.get('') is None or head.get('as') is None:
            self.problem('syntax.statement', node.start)
            return
        profile = head['as']
        if profile[3] is not None:                                       # sbn::erd selects a recipe, with its bare names
            if profile[3] != 'sbn' or profile[0] not in _RECIPES:
                self.problem('profile.unknown', node.start)
            return self._recipe(node, 'view', head, identity)
        if profile[0] not in registered()[2]:
            self.problem('profile.unknown', node.start)
        facts = self._settings(node, False)
        self._add('view', identity, profile[0], head[''][0], facts, head.get('title'), node, 'view')
        self.count += 1                                                  # the place of the view in the work area has an identity too
        self._view_items(node, False)

    def _view_items(self, node, bare):
        for child in node.children:
            word = re.match(r'[a-z]+(?=[\s:]|$)', child.text)
            word = word.group() if word else ''
            if word == 'use':
                self.count += 1
                head = self._header(child, 'use', ('named',))
                if head is None or head.get('') is None or 'named' in head and head['named'] is None:
                    self.problem('syntax.statement', child.start)
                    continue
                value = head['']
                self.references.append((value[3], value[0], value[0], value[2], 'use'))
                if 'named' in head:
                    self._declare(head['named'][0], child, 'sbn-use-%d' % self.count)
                for under in child.children:
                    if under.text != 'with' and not under.text.startswith('with '):
                        self.problem('syntax.statement', under.start)
                self._settings(child, False)
            elif word in ('element', 'relation', 'connect') :
                self._definition(child, word, node)
                self.count += 1
            elif word in ('with', 'notes', 'defaults', 'style'):
                continue
            elif not bare:
                self.problem('syntax.statement', child.start)
            else:
                self._bare(child)

    def _bare(self, node):
        """A bare name in a short view declares an element of the view's usual kind, and so do the names under it."""
        head = self._header(node, '', ('from',))
        if head is None or head.get('') is None:
            return
        self._declare(head[''][0], node, self._next('element'))
        row = Row('definition', 'sbn-element-%d' % self.count, self.doc.name, None, head[''][0], {'written_as_row': True}, node)
        self.doc.records.append(row)
        self.count += 1

    def _recipe(self, node, word, head=None, identity=None):
        """A view in the short form. Its rows follow rules of their own; names and references in it count, the rest is left to the program that draws it."""
        identity = identity or self._next('view')
        head = head or self._header(node, word, ('as',))
        if head is None or head.get('') is None:
            self.problem('syntax.statement', node.start)
            return
        facts = self._settings(node, False)
        self._add('view', identity, word, head[''][0], facts, head.get('title'), node, 'view')
        self.count += 1
        if word != 'bar' and not (word == 'view' and head['as'][0] == 'bar'):
            self._view_items(node, True)

    def _other(self, node, word):
        """A statement Studio takes nothing from: its name counts, and it may hold what is asked for by name."""
        identity = self._next(word)
        name = None
        if word in ('data', 'notes') and node.body is not None or word not in ('data', 'notes'):
            head = self._header(node, word, ('as', 'from', 'text'))
            if head is None:
                self.problem('syntax.statement', node.start)
                return
            name = head[''][0] if head.get('') else None
        facts = self._settings(node, False) if node.body is None else {}
        kind = {'document': 'view', 'notes': 'view'}.get(word, word)
        self._add(kind, identity, None, name, facts, None, node, word if word in ('data', 'source') else '')
        if kind == 'view':
            self.count += 1


def _length(text):
    return len(text) + (0 if text.isascii() else sum(char > '\uffff' for char in text))


def _list(value):
    return value if isinstance(value, list) else []


def _typed(text):
    """A word that is not in quotes: a number, true, false, null, an empty record or list, or else the text itself."""
    if text in ('true', 'false'):
        return text == 'true'
    if text == 'null':
        return None
    if text == 'empty record':
        return {}
    if text == 'empty list':
        return []
    found = _NUMBER.fullmatch(text)
    if not found:
        return text
    if not found[1] and not found[2] and len(text) < 400:
        return int(text)
    number = float(text)
    if number in (float('inf'), float('-inf')):
        return text
    return int(number) if number.is_integer() and abs(number) < 2 ** 53 else number


def _inside(holder, place):
    """Where a path in a file leads, or ``None`` when it would leave the folder the files are in."""
    if '\\' in place or '\0' in place:
        return None
    if place.startswith('/') or re.match(r'[A-Za-z][A-Za-z0-9+.-]*:', place):
        return place                                                     # never among the supplied files, so it is reported as missing
    path = posixpath.normpath(posixpath.join(posixpath.dirname(holder), place))
    return None if path == '..' or path.startswith('../') else path


def exact(facts):
    """The facts Studio wrote about an element, with texts of several lines put back (``ddn_source.record_definition`` wrote them on one line)."""
    record = (facts.get('metadata') or {}).get('x_record') if isinstance(facts.get('metadata'), dict) else None
    if record is None or not record.get('exact_text_json'):
        return record
    try:
        texts = json.loads(record['exact_text_json'])
        if not isinstance(texts, dict) or len(texts) > 1024:
            raise ValueError
        record = json.loads(json.dumps(record))
        for written, text in texts.items():
            path = json.loads(written)
            if not isinstance(path, list) or not 1 <= len(path) <= 32 or not isinstance(text, str) or not re.search('[\r\n\0]', text):
                raise ValueError
            owner = record
            for part in path[:-1]:
                owner = _step(owner, part)
            if _step(owner, path[-1]) != ddn._display(text):
                raise ValueError
            owner[path[-1]] = text
    except (ValueError, TypeError, KeyError, IndexError, RecursionError):
        raise Refused('Invalid exact text mapping') from None
    return record


def _step(owner, part):
    if isinstance(owner, dict) and isinstance(part, str) or isinstance(owner, list) and type(part) is int and part >= 0:
        return owner[part]
    raise ValueError


def _resolve(readers):
    """Looks up every reference of the files that were opened together, and writes the identity it leads to into the facts."""
    problems = []
    for reader in readers.values():
        seen = [row.id for row in reader.doc.records]
        reader.ids = {identity for identity, times in Counter(seen).items() if times == 1}      # an identity used twice leads nowhere
    for reader in readers.values():
        for file, name, identity, offset, purpose in reader.references:
            target = reader if file is None else readers.get(_inside(reader.doc.name, file))
            row = None
            if target is not None:
                by_name = target.names.get(unicodedata.normalize('NFC', name)) if name is not None else None
                if purpose == 'use':
                    row = by_name or (identity if identity in target.ids else None)
                elif name is not None:
                    row = by_name if identity is None or by_name == identity else None
                else:
                    row = identity if identity in target.ids else None
            if row is None:
                problems.append({'code': 'reference.unresolved', 'source': reader.doc.name, 'offset': reader.doc.units(offset)})
    return problems


def target(reference, holder, documents):
    """``(file, identity)`` of a reference in an admitted file."""
    if isinstance(reference, str):
        reference = {'name': reference}
    file = _inside(holder, str(reference['file'])) if reference.get('file') else holder
    identity = reference.get('id')
    if identity is None:
        identity = documents[file].names.get(unicodedata.normalize('NFC', str(reference.get('name'))))
    return file, str(identity)


def _ownership(documents, files):
    """Members are listed once, and nothing is a member of itself, directly or through others."""
    edges = {}
    for file in files:
        for row in documents[file].records:
            members = row.facts.get('members')
            if row.kind != 'definition' or not members:
                continue
            if not isinstance(members, list):
                return [{'code': 'property.value', 'source': file, 'offset': documents[file].units(row.line.start)}]
            found = [target(member, file, documents) for member in members if isinstance(member, (dict, str)) and member]
            if len(found) != len(members) or len(set(found)) != len(found):
                return [{'code': 'SBN-PROPERTY-UNIQUEITEMS', 'source': file, 'offset': documents[file].units(row.line.start)}]
            edges[(file, row.id)] = found
    done = set()
    for start in edges:
        path, pending = set(), [(start, False)]
        while pending:
            node, leaving = pending.pop()
            if leaving:
                path.discard(node)
                done.add(node)
            elif node in path:
                return [{'code': 'SBN-OWNERSHIP-CYCLE', 'source': node[0], 'offset': 0}]
            elif node not in done and node in edges:
                path.add(node)
                pending.append((node, True))
                pending.extend((child, False) for child in edges[node])
    return []


def admit(snapshot, module=None, seconds=60):
    """The admitted files of a workspace by name, or :class:`Refused`.

    With ``module``, every native fact has to belong to that mapping. Every file is read, also one that no other file includes; each is opened with the files it
    includes, and a reference may only lead to those."""
    files = snapshot.get('files') if isinstance(snapshot, dict) else None
    if (not isinstance(files, dict) or snapshot.get('format') != ddn.FORMAT or not 1 <= len(files) <= MAX_FILES or snapshot.get('entry') not in files or
            not isinstance(snapshot.get('view'), str) or not snapshot['view']):
        raise Refused('Invalid source-workspace envelope')
    for name, text in files.items():
        if (not isinstance(name, str) or not isinstance(text, str) or not text.strip(SPACE) or _length(text) > MAX_UNITS or not name.endswith('.sbnd') or
                re.search(r'[\\:\0]', name) or any(part in ('', '.', '..') for part in name.split('/'))):
            raise Refused('Invalid source-workspace file')
    deadline, readers, documents, views, definitions, selected = time.monotonic() + seconds, {}, {}, 0, 0, False

    def reader_of(name):
        if name not in readers:
            readers[name] = _Reader(name, files[name], deadline).read()
        return readers[name]

    for opened in files:
        if time.monotonic() > deadline:
            raise TooLong()
        if opened in documents:
            continue
        together, pending, problems, unsound, missing = {}, [opened], [], [], False
        while pending:
            name = pending.pop(0)
            if name in together:
                continue
            reader = together[name] = reader_of(name)
            problems += reader.problems
            unsound += reader.model
            for place in reader.includes:
                path = _inside(name, place)
                if path in files:
                    pending.append(path)
                elif not missing:
                    missing = True
                    problems.insert(0, {'code': 'include.missing', 'source': None, 'offset': 0})
        problems += _resolve(together)
        identities = [row.id for reader in together.values() for row in reader.doc.records if not row.id.startswith('sbn-')]
        if not problems and len(set(identities)) != len(identities):
            problems.append({'code': 'reference.id-duplicate', 'source': None, 'offset': 0})
        if problems:
            raise Refused('Invalid SBN source', problems)
        for reader in together.values():
            reader.doc.names = reader.names
            documents.setdefault(reader.doc.name, reader.doc)
        unsound += _ownership(documents, together)
        if unsound:
            raise Refused('Incomplete SBN model', unsound)
    for name, document in documents.items():
        for row in document.records:
            if row.kind == 'view':
                views += 1
                selected = selected or name == snapshot['entry'] and row.id == snapshot['view']
            elif row.kind == 'definition':
                definitions += 1
                facts = exact(row.facts)
                if module and facts is not None:
                    owner = facts.get('module')
                    if not isinstance(owner, str) or owner != module and not owner.startswith(module + '.'):
                        raise Refused('Foreign native mapping')
    if views > MAX_VIEWS:
        raise Refused('Workspace view limit exceeded')
    if definitions > MAX_DEFINITIONS:
        raise Refused('Workspace definition limit exceeded')
    if not selected:
        raise Refused('Missing selected workspace view')
    return documents
