##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Read Nagios-format object definitions and the main configuration file.

Everything here is a pure function of the text it is given. Nothing opens a
file by itself: the loader reads through two small functions the caller
supplies (list a folder, read a file), so a test can use a dictionary and the
importer can restrict what is read to the folder the person chose.

Findings are plain-language messages with a stable ``code``, the file and the
line, so the "check the configuration" action (HR-NAG-CFG-15) can list them and
the interface can translate them.
"""

import posixpath
import re
from dataclasses import dataclass, field
from typing import Callable, Dict, List, Optional, Tuple

OBJECT_TYPES = (
    'timeperiod', 'command', 'contact', 'contactgroup', 'host', 'hostgroup',
    'service', 'servicegroup', 'hostdependency', 'servicedependency',
    'hostescalation', 'serviceescalation',
)
# Old extended-information objects: read and kept, reported as obsolete.
OBSOLETE_TYPES = ('hostextinfo', 'serviceextinfo')

ERROR = 'error'
WARNING = 'warning'


@dataclass(frozen=True)
class Finding:
    severity: str          # 'error' or 'warning'
    code: str              # stable, for translation and tests
    message: str           # plain language
    file: Optional[str] = None
    line: Optional[int] = None
    object: Optional[str] = None

    def __str__(self):
        where = ''
        if self.file:
            where = '%s%s: ' % (self.file, ':%d' % self.line if self.line
                                else '')
        return '%s%s' % (where, self.message)


@dataclass
class Definition:
    """One ``define <type> { ... }`` block, as written."""
    type: str
    attrs: Dict[str, str] = field(default_factory=dict)   # name -> value
    lines: Dict[str, int] = field(default_factory=dict)   # name -> line
    file: Optional[str] = None
    line: Optional[int] = None

    @property
    def name(self):
        """The template name, or the object's own name, or ``None``."""
        return self.attrs.get('name')

    @property
    def is_template(self):
        return self.attrs.get('register', '1').strip() == '0'


@dataclass
class ParseResult:
    definitions: List[Definition] = field(default_factory=list)
    findings: List[Finding] = field(default_factory=list)


@dataclass
class MainConfig:
    """The main configuration file: every option in order, repeats kept."""
    options: List[Tuple[str, str, int]] = field(default_factory=list)
    findings: List[Finding] = field(default_factory=list)

    def values(self, name):
        return [v for n, v, _ in self.options if n == name]


_DEFINE = re.compile(r'^define\s+([A-Za-z_]+)\s*(\{)?\s*$')
_DIRECTIVE = re.compile(r'^(\S+)\s*(.*)$')
# A time period's lines are "<which days> <time ranges>", and which days can be several words ("january 1", "monday 3 may").
_TIME_RANGES = re.compile(r'^(.*?)\s+(\d{1,2}:\d{2}\s*-\s*\d{1,2}:\d{2}(?:\s*,\s*\d{1,2}:\d{2}\s*-\s*\d{1,2}:\d{2})*)$')
TIMEPERIOD_SETTINGS = ('timeperiod_name', 'alias', 'name', 'use', 'register', 'exclude')


def _clean(raw):
    """A line without its comment and trailing space (an escaped semicolon
    stays a semicolon). A line that starts with ``#`` or ``;`` is all
    comment."""
    stripped = raw.strip()
    if stripped.startswith('#') or stripped.startswith(';'):
        return ''
    out = []
    i = 0
    while i < len(raw):
        ch = raw[i]
        if ch == '\\' and i + 1 < len(raw) and raw[i + 1] == ';':
            out.append(';')
            i += 2
            continue
        if ch == ';':
            break
        out.append(ch)
        i += 1
    return ''.join(out).strip()


def _lines(text):
    if text.startswith('﻿'):
        text = text[1:]
    return text.replace('\r\n', '\n').replace('\r', '\n').split('\n')


def parse_objects(text, file=None):
    """Read the definitions in one file's text."""
    result = ParseResult()
    current = None
    expecting_brace = None      # a Definition waiting for its opening brace
    for number, raw in enumerate(_lines(text), 1):
        line = _clean(raw)
        if not line:
            continue
        if expecting_brace is not None:
            if line == '{':
                current, expecting_brace = expecting_brace, None
                continue
            result.findings.append(Finding(
                ERROR, 'missing-brace',
                'The definition that starts here has no opening "{".',
                file, expecting_brace.line))
            expecting_brace = None
        if current is None:
            match = _DEFINE.match(line)
            if not match:
                result.findings.append(Finding(
                    ERROR, 'outside-definition',
                    'This line is outside any "define" block and is ignored: '
                    '"%s".' % line[:60], file, number))
                continue
            kind = match.group(1)
            definition = Definition(kind, file=file, line=number)
            if kind in OBJECT_TYPES:
                pass
            elif kind in OBSOLETE_TYPES:
                result.findings.append(Finding(
                    WARNING, 'obsolete-object',
                    'The object type "%s" is obsolete: Studio keeps it but '
                    'does not use it.' % kind, file, number))
            else:
                result.findings.append(Finding(
                    ERROR, 'unknown-object-type',
                    'Studio does not know the object type "%s".' % kind,
                    file, number))
            result.definitions.append(definition)
            if match.group(2):
                current = definition
            else:
                expecting_brace = definition
            continue
        if line == '}':
            current = None
            continue
        match = _DIRECTIVE.match(line)
        name, value = match.group(1), match.group(2).strip()
        if current.type == 'timeperiod' and name not in TIMEPERIOD_SETTINGS:
            days = _TIME_RANGES.match(line)
            if days:
                name, value = ' '.join(days.group(1).split()), days.group(2)
        if name in current.attrs:
            result.findings.append(Finding(
                WARNING, 'repeated-setting',
                'The setting "%s" appears twice in this definition; the '
                'last value is used.' % name, file, number))
        current.attrs[name] = value
        current.lines[name] = number
    if expecting_brace is not None:
        result.findings.append(Finding(
            ERROR, 'missing-brace',
            'The definition that starts here has no opening "{".',
            file, expecting_brace.line))
    if current is not None:
        result.findings.append(Finding(
            ERROR, 'unclosed-definition',
            'This "%s" definition is never closed with "}".' % current.type,
            file, current.line))
    return result


def parse_main_config(text, file=None):
    """Read ``name=value`` lines, keeping every line and every repeat."""
    config = MainConfig()
    for number, raw in enumerate(_lines(text), 1):
        line = _clean(raw)
        if not line:
            continue
        if '=' not in line:
            config.findings.append(Finding(
                WARNING, 'not-an-option',
                'This line is not "name=value" and is ignored: "%s".'
                % line[:60], file, number))
            continue
        name, _, value = line.partition('=')
        config.options.append((name.strip(), value.strip(), number))
    return config


@dataclass
class Loaded:
    definitions: List[Definition] = field(default_factory=list)
    main: Optional[MainConfig] = None
    files_read: List[str] = field(default_factory=list)
    findings: List[Finding] = field(default_factory=list)


def _inside(base, path):
    """The normalised path if it is under ``base``, else ``None``."""
    candidate = posixpath.normpath(
        path if posixpath.isabs(path) else posixpath.join(base, path))
    base = posixpath.normpath(base)
    if candidate == base or candidate.startswith(base.rstrip('/') + '/'):
        return candidate
    return None


def load_configuration(main_path, read_text, list_folder):
    """Read a main configuration and every object file it names.

    ``read_text(path)`` returns a file's text and ``list_folder(path)`` returns
    ``(path, is_folder)`` for each entry of a folder. The loader only asks for
    paths under the main file's own folder; a ``cfg_file`` or ``cfg_dir`` that
    points elsewhere is reported and not read, so importing a configuration can
    never read files outside what the person chose.
    """
    loaded = Loaded()
    base = posixpath.dirname(main_path) or '.'
    try:
        main_text = read_text(main_path)
    except (OSError, KeyError) as exc:
        loaded.findings.append(Finding(
            ERROR, 'cannot-read', 'The main file cannot be read: %s.'
            % exc.__class__.__name__, main_path))
        return loaded
    loaded.files_read.append(main_path)
    loaded.main = parse_main_config(main_text, main_path)
    loaded.findings.extend(loaded.main.findings)

    wanted = []
    for name, value, number in loaded.main.options:
        if name == 'cfg_file':
            wanted.append((value, False, number))
        elif name == 'cfg_dir':
            wanted.append((value, True, number))
    seen = set()

    def read_object_file(path, number):
        if path in seen:
            return
        seen.add(path)
        try:
            text = read_text(path)
        except (OSError, KeyError):
            loaded.findings.append(Finding(
                ERROR, 'cannot-read',
                'The file "%s" is named in the main file but cannot be read.'
                % path, main_path, number))
            return
        loaded.files_read.append(path)
        parsed = parse_objects(text, path)
        loaded.definitions.extend(parsed.definitions)
        loaded.findings.extend(parsed.findings)

    def walk(folder, number):
        try:
            entries = sorted(list_folder(folder))
        except (OSError, KeyError):
            loaded.findings.append(Finding(
                ERROR, 'cannot-read',
                'The folder "%s" is named in the main file but cannot be '
                'read.' % folder, main_path, number))
            return
        for entry, is_folder in entries:
            inside = _inside(base, entry)
            if inside is None:
                continue
            if is_folder:
                walk(inside, number)
            elif inside.endswith('.cfg'):
                read_object_file(inside, number)

    for value, is_folder, number in wanted:
        path = _inside(base, value)
        if path is None:
            loaded.findings.append(Finding(
                WARNING, 'outside-folder',
                '"%s" is outside the folder you chose, so it was not read.'
                % value, main_path, number))
            continue
        if is_folder:
            walk(path, number)
        else:
            read_object_file(path, number)
    return loaded


def split_command_call(value):
    """``check_ping!100,20%!500,60%`` to ``('check_ping', ['100,20%', ...])``."""
    parts = (value or '').split('!')
    return parts[0].strip(), [p for p in parts[1:]]
