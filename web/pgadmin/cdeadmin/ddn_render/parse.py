##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Read SBN text into a tree and into the records a view draws.

SBN text is indentation structured: a line is a keyword (or ``item``) followed by words and quoted strings, and the lines indented under it are its children. This
module reads that structure (``parse_tree``), then collects elements, relations and views (``read_document``) with their properties as nested dictionaries; a
repeated ``item`` becomes a list. It does not validate: SBN's own verifier does that. Triple-quoted strings (``\"\"\"``) hold text with line breaks.
"""

from __future__ import annotations

import contextlib
import re
import threading
from dataclasses import dataclass, field
from typing import Any, Iterable, Iterator

_TOKEN = re.compile(r'"((?:[^"]|"")*)"|(::"(?:[^"]|"")*"|\S+)')

LONG_EDGE = '\ue000'                                        # beside the quotes of a long text that Studio wrote: such a text may hold any quotes itself


def long_text_at(line: str) -> int | None:
    """Where a text of several lines opens in the line (three quotes), else ``None``. The notation itself has no such form and reads three quotes as one quote
    and a doubled one, so a line that is complete by that rule, such as ``title \"""Hello"" said Ann"``, opens nothing."""
    if '"""' not in line:
        return None
    for found in _TOKEN.finditer(line):
        if line.startswith('"""', found.start()) and (line.startswith(LONG_EDGE, found.start() + 3) or line[found.end():found.end() + 1].strip() not in ('', ':')):
            return found.start()
    return None


def long_text_close(line: str, at: int) -> str:
    """What ends the long text that opens at this place."""
    return LONG_EDGE + '"""' if line.startswith(LONG_EDGE, at + 3) else '"""'


def long_text_lines(lines: Iterable[str]) -> list[bool]:
    """For every line, whether it lies inside a long text that opened on a line before it."""
    inside, close = [], ''
    for line in lines:
        inside.append(bool(close))
        if close:
            close = '' if close in line else close
        elif '"""' in line and not line.lstrip().startswith('//') and (at := long_text_at(line)) is not None:
            close = long_text_close(line, at)
            close = '' if close in line[at + 3:] else close
    return inside


class DDNParseError(Exception):
    """The text is not SBN's indentation structure."""


@dataclass
class Node:
    tokens: list[str]
    quoted: list[bool]
    children: list['Node'] = field(default_factory=list)
    line: int = 0

    @property
    def head(self) -> str:
        return self.tokens[0] if self.tokens else ''


def _unquote(raw: str) -> str:
    return raw.replace('""', '"')                            # a doubled quote is one quote; a backslash is an ordinary character


_held = threading.local()


@contextlib.contextmanager
def remembered() -> Iterator[None]:
    """Within this block a text is read once, however often it is asked for. A reader must not change the nodes it is given."""
    if getattr(_held, 'trees', None) is not None:
        yield
        return
    _held.trees, _held.expanded = {}, {}
    try:
        yield
    finally:
        _held.trees = _held.expanded = None


def parse_tree(text: str) -> list[Node]:
    """The lines of an SBN document as a forest of nodes (:func:`_read_tree`), read once inside :func:`remembered`."""
    trees = getattr(_held, 'trees', None)
    if trees is None:
        return _read_tree(text)
    if text not in trees:
        trees[text] = _read_tree(text)
    return trees[text]


def _long_form(text: str) -> str:
    """The text with what people write short written out (:mod:`short_form`), worked out once inside :func:`remembered`."""
    from .short_form import expanded
    held = getattr(_held, 'expanded', None)
    if held is None:
        return expanded(text)
    if text not in held:
        held[text] = expanded(text)
    return held[text]


def _read_tree(text: str) -> list[Node]:
    """The lines of an SBN document as a forest of nodes, children by indentation (four spaces a level is typical; any consistent deeper indent nests)."""
    roots: list[Node] = []
    stack: list[tuple[int, Node]] = []
    lines = text.replace('\r\n', '\n').split('\n')
    number = 0
    while number < len(lines):
        raw = lines[number]
        number += 1
        if not raw.strip() or raw.lstrip().startswith('//'):
            continue
        indent = len(raw) - len(raw.lstrip(' '))
        body = raw.strip()
        start = long_text_at(body)
        if start is not None:                               # a long text may run over several lines
            close = long_text_close(body, start)
            rest = raw.lstrip()[start + len(close):]
            collected = []
            while close not in rest and number < len(lines):
                collected.append(rest)
                rest = lines[number]
                number += 1
            collected.append(rest.split(close)[0])
            value = '\n'.join(collected)
            head = body[:start]
            tokens = [m.group(1) if m.group(1) is not None else m.group(2) for m in _TOKEN.finditer(head)]
            quoted = [m.group(1) is not None for m in _TOKEN.finditer(head)]
            tokens = [_unquote(t) if q else t for t, q in zip(tokens, quoted)] + [value]
            quoted.append(True)
        else:
            matches = list(_TOKEN.finditer(body))
            tokens = [_unquote(m.group(1)) if m.group(1) is not None else m.group(2) for m in matches]
            quoted = [m.group(1) is not None for m in matches]
        node = Node(tokens, quoted, [], number)
        while stack and stack[-1][0] >= indent:
            stack.pop()
        (stack[-1][1].children if stack else roots).append(node)
        stack.append((indent, node))
    return roots


def _scalar(token: str, quoted: bool) -> Any:
    if quoted:
        return token
    if token in ('true', 'false'):
        return token == 'true'
    if token == 'null':
        return None
    try:
        return float(token) if re.search(r'[.eE]', token) else int(token)
    except ValueError:
        return token


def to_value(node: Node) -> Any:
    """The value of a property node: a scalar, or a dictionary of its children (a repeated ``item`` becomes a list under ``items``)."""
    args = [_scalar(t, q) for t, q in zip(node.tokens[1:], node.quoted[1:])]
    if not node.children:
        if node.tokens[1:] == ['empty', 'list'] and not any(node.quoted[1:]):
            return {'items': []}
        return args[0] if len(args) == 1 else (args if args else True)
    out: dict[str, Any] = {}
    items: list[Any] = []
    for child in node.children:
        if child.head == 'item':
            items.append(to_value(Node(['item'] + child.tokens[1:], ['item'] and [False] + child.quoted[1:], child.children, child.line)) if child.children else
                         (_scalar(child.tokens[1], child.quoted[1]) if len(child.tokens) > 1 else True))
        else:
            out[child.head] = to_value(child)
    if items:
        out['items'] = items
    if args:
        out['value'] = args[0] if len(args) == 1 else args
    return out


def properties(node: Node) -> dict[str, Any]:
    """The ``with`` block of a record as a dictionary."""
    merged: dict[str, Any] = {}
    for child in node.children:
        if child.head == 'with':
            for prop in child.children:
                merged[prop.head] = to_value(prop)
    return merged


@dataclass
class Record:
    kind: str                       # element, relation, view, data, selection (a named selection rule)
    id: str
    role: str
    props: dict[str, Any]
    endpoints: list[str] = field(default_factory=list)
    uses: list[dict[str, Any]] = field(default_factory=list)      # a view's appearance records: {'target', 'name', 'props'}


def read_document(text: str) -> dict[str, Any]:
    """The elements, relations and views of an SBN document, in the order written. The short form is read too; a mistake in it is a :class:`DDNParseError`."""
    records: list[Record] = []
    version = ''
    for node in parse_tree(_long_form(text)):
        if node.head == 'version' and len(node.tokens) > 1:
            version = node.tokens[1]
        elif node.head == 'data' and len(node.tokens) >= 2:                    # a data record (columns and rows), written ``data "id"`` with no role
            records.append(Record('data', node.tokens[1], node.tokens[3] if len(node.tokens) >= 4 and node.tokens[2] == 'as' else '', properties(node)))
        elif node.head == 'selection' and len(node.tokens) >= 2 and 'as' not in node.tokens[2:3]:        # a named selection rule, written ``selection "Name"``
            records.append(Record('selection', node.tokens[1], '', properties(node)))
        elif node.head in ('element', 'relation', 'view') and len(node.tokens) >= 4 and node.tokens[2] == 'as':
            record = Record(node.head, node.tokens[1], node.tokens[3], properties(node))
            for child in node.children:
                if child.head == 'endpoint' and len(child.tokens) > 1:
                    record.endpoints.append(child.tokens[1])
                elif child.head == 'use' and len(child.tokens) >= 2:
                    record.uses.append({'target': child.tokens[1], 'name': child.tokens[3] if len(child.tokens) > 3 else '', 'props': properties(child)})
            if node.head == 'relation' and not record.endpoints:                # endpoints written as an ``endpoints`` property list
                for item in (record.props.get('endpoints') or {}).get('items', []):
                    target = (item.get('definition') or {}).get('id') if isinstance(item, dict) else None
                    if target:
                        record.endpoints.append(target)
            records.append(record)
    return {'version': version, 'records': records}
