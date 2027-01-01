##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""One document from a file and the files it includes (SBN language reference, "One workarea and included files").

The drawing code reads one text. ``merged`` writes one: the entry file, then the content of every file it reaches through ``include``. A name belongs to the file
that declares it, so a name of another file becomes ``file::name``, in its declaration and wherever it is referred to. An included file's own views are left
out: the view that is drawn is the entry file's. The result is for drawing only and is never saved."""

from __future__ import annotations

import posixpath
from typing import Any, Mapping

from . import parse, short_form

NOT_JOINED = ('version', 'include', 'style', 'workarea', 'view')
MARK = '::'


def _target(name: str, source: str) -> str:
    """An included file's name, relative to the file that names it."""
    return posixpath.normpath(posixpath.join(posixpath.dirname(source), name))


def reached(files: Mapping[str, str], entry: str) -> tuple[list[str], list[dict[str, Any]]]:
    """The included files in the order they are met, each once (files may include each other), and a diagnostic for each one that is missing."""
    order, missing, waiting = [entry], [], [entry]
    while waiting:
        source = waiting.pop(0)
        for line in str(files[source]).split('\n'):
            if not line.startswith('include '):
                continue
            node = parse.parse_tree(line)[0]
            name = _target(node.tokens[1], source) if len(node.tokens) > 1 else ''
            if name in files:
                if name not in order:
                    order.append(name)
                    waiting.append(name)
            elif name:
                missing.append({'code': 'SBN-INCLUDE-MISSING', 'severity': 'error', 'message': 'The included file %s is not there' % name, 'target': None})
    return order[1:], missing


def _write(node: parse.Node, depth: int, out: list[str]) -> None:
    out.append('    ' * depth + ' '.join(short_form.quoted(t) if q else t for t, q in zip(node.tokens, node.quoted)))
    for child in node.children:
        _write(child, depth + 1, out)


def _name(name: str, file: str, entry: str) -> str:
    return name if file == entry else file + MARK + name


def _requalify(node: parse.Node, file: str, entry: str) -> None:
    """Give every name inside ``node`` the name it has in the merged document. The columns of a table are not names."""
    if node.head == 'columns':
        return
    if node.head in ('endpoint', 'use') and len(node.tokens) > 1:
        value, rest = node.tokens[1], node.tokens[2] if len(node.tokens) > 2 else ''
        if rest.startswith(MARK):                                            # "file"::name
            local = rest[len(MARK):]
            if local.startswith('"'):
                local = local[1:-1].replace('""', '"')
            extra = 3
            if not local and len(node.tokens) > 3:
                local, extra = node.tokens[3], 4
            node.tokens[1:extra], node.quoted[1:extra] = [_name(local, _target(value, file), entry)], [True]
        else:
            node.tokens[1], node.quoted[1] = _name(value, file, entry), True
    source = next((c for c in node.children if c.head == 'file' and len(c.tokens) > 1), None)
    identity = next((c for c in node.children if c.head == 'id' and len(c.tokens) > 1), None)
    if identity is not None:
        identity.tokens[1] = _name(identity.tokens[1], _target(source.tokens[1], file) if source is not None else file, entry)
        identity.quoted[1] = True
        if source is not None:
            node.children.remove(source)
    for child in node.children:
        _requalify(child, file, entry)


def merged(files: Mapping[str, str], entry: str) -> tuple[str, list[dict[str, Any]]]:
    """The text to draw, in the long form, and what was wrong with the files. A file in that form that includes nothing is returned as it is."""
    files = short_form.Files(files, entry)
    text = files[entry]
    if entry in files.failed:                                                          # a mistake in the opened file: its own text, so that the lines keep their numbers
        return text, files.faults
    others, missing = reached(files, entry)
    missing += files.faults
    if not others:
        return text, missing
    out: list[str] = []
    for file in [entry, *others]:
        for node in parse.parse_tree(str(files[file])):
            if file != entry and node.head in NOT_JOINED or node.head == 'include':
                continue
            if node.head in ('element', 'relation', 'data', 'selection') and len(node.tokens) > 1:
                block = next((c for c in node.children if c.head == 'with'), None)
                if node.head == 'element' and file != entry:                  # an element without a title shows its name, not the name it has here
                    if block is None:
                        block = parse.Node(['with'], [False])
                        node.children.insert(0, block)
                    if not any(c.head == 'title' for c in block.children):
                        block.children.insert(0, parse.Node(['title', node.tokens[1]], [False, True]))
                node.tokens[1], node.quoted[1] = _name(node.tokens[1], file, entry), True
            _requalify(node, file, entry)
            _write(node, 0, out)
    return '\n'.join(out) + '\n', missing
